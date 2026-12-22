"""Bounded Timeline history per signed-in session. No client-supplied row data."""

from collections import OrderedDict, deque
from dataclasses import dataclass
from threading import Lock
from typing import Annotated, Callable
from uuid import UUID

from fastapi import Depends, Header, HTTPException
from psycopg import IntegrityError, sql

from app.core.accounts import SignedIn
from app.core.db import Connection
from app.submissions import service


@dataclass
class Snapshot:
    row: dict | None
    items: list[dict]
    hours: dict | None
    extra_teams: list[int]


@dataclass
class Change:
    token: UUID
    project: str
    submission: int
    before: Snapshot | None
    order: dict
    after: Snapshot
    revision: dict


# Limit memory even if users leave without undoing. A restart invalidates pending undo.
_changes: OrderedDict[UUID, deque[Change]] = OrderedDict()
_lock = Lock()


def _read(conn: Connection, sid: int) -> Snapshot:
    args = (sid,)
    return Snapshot(
        conn.execute("SELECT * FROM submissions WHERE submission_id=%s FOR UPDATE", args).fetchone(),
        conn.execute("SELECT * FROM submission_items WHERE submission_id=%s ORDER BY drawing_id", args).fetchall(),
        conn.execute("SELECT * FROM collecting_hours_files WHERE submission_id=%s FOR UPDATE", args).fetchone(),
        [r["team_id"] for r in conn.execute(
            "SELECT team_id FROM submission_extra_teams WHERE submission_id=%s ORDER BY team_id", args
        )],
    )


def _revision(conn, pid):
    return conn.execute(
        "SELECT p.created_at, array_agg(s.submission_id ORDER BY s.submission_id) AS ids, "
        "array_agg(s.versand_nr ORDER BY s.submission_id) AS numbers, "
        "array_agg(s.xmin::text ORDER BY s.submission_id) AS versions "
        "FROM projects p LEFT JOIN submissions s USING (project_id) "
        "WHERE p.project_id=%s GROUP BY p.created_at", (pid,)
    ).fetchone()


def timeline_action(user: SignedIn, x_timeline_action: Annotated[UUID | None, Header()] = None):
    def run(conn: Connection, operation: Callable, *, sid=None, project=None, creating=False):
        if x_timeline_action is None:
            return operation()
        with conn.transaction():
            if project is None:
                row = conn.execute("SELECT project_id FROM submissions WHERE submission_id=%s", (sid,)).fetchone()
                if not row:
                    raise service.submission_not_found(sid)
                project = row["project_id"]
            if not service._lock_project(conn, project):
                raise HTTPException(409, "Project no longer available.")
            order = _revision(conn, project)
            before = None if creating else _read(conn, sid)
            result = operation()
            if creating:
                sid = result["submission_id"]
            change = Change(x_timeline_action, project, sid, before, order, _read(conn, sid), _revision(conn, project))
        with _lock:
            _changes.setdefault(user.session_id, deque(maxlen=50)).append(change)
            _changes.move_to_end(user.session_id)
            if len(_changes) > 64:
                _changes.popitem(last=False)
        return result
    return run


TimelineAction = Annotated[Callable, Depends(timeline_action)]


def _restore(conn: Connection, change: Change):
    pid, sid, before = change.project, change.submission, change.before
    if (not service._lock_project(conn, pid) or _revision(conn, pid) != change.revision
            or _read(conn, sid) != change.after):
        raise HTTPException(409, "Submissions have changed. Refresh the timeline before making further changes.")

    # Free all previous numbers, including ties and imported numbers that had gaps.
    offset = 1 + max(n or 0 for n in change.order["numbers"] + change.revision["numbers"])
    conn.execute("UPDATE submissions SET versand_nr=versand_nr+%s WHERE project_id=%s", (offset, pid))
    if before is None:
        conn.execute("DELETE FROM submissions WHERE submission_id=%s AND project_id=%s", (sid, pid))
    else:
        if change.after.row is None:
            conn.execute(
                sql.SQL("INSERT INTO submissions ({}) OVERRIDING SYSTEM VALUE VALUES ({})").format(
                    sql.SQL(",").join(map(sql.Identifier, before.row)),
                    sql.SQL(",").join(sql.Placeholder() for _ in before.row),
                ), tuple(before.row.values()),
            )
            if before.hours:
                conn.execute(
                    "INSERT INTO collecting_hours_files (submission_id,file_extension,original_name,uploaded_at) "
                    "VALUES (%(submission_id)s,%(file_extension)s,%(original_name)s,%(uploaded_at)s)", before.hours
                )
        else:
            fields = [key for key in before.row if key not in ("submission_id", "project_id", "versand_nr")]
            conn.execute(
                sql.SQL("UPDATE submissions SET {} WHERE submission_id=%(submission_id)s").format(
                    sql.SQL(",").join(sql.SQL("{}={}").format(sql.Identifier(k), sql.Placeholder(k)) for k in fields)
                ), before.row,
            )
        if before.extra_teams != change.after.extra_teams:
            service._set_extra_teams(conn, sid, before.extra_teams)
        if before.items != change.after.items:
            conn.execute("DELETE FROM submission_items WHERE submission_id=%s", (sid,))
            with conn.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO submission_items (submission_id,drawing_id,revision_index,assigned_team_id) "
                    "VALUES (%(submission_id)s,%(drawing_id)s,%(revision_index)s,%(assigned_team_id)s)", before.items
                )
    conn.execute(
        "UPDATE submissions s SET versand_nr=v.nr FROM unnest(%s::bigint[],%s::integer[]) AS v(id,nr) "
        "WHERE s.project_id=%s AND s.submission_id=v.id",
        (change.order["ids"], change.order["numbers"], pid),
    )


def undo(conn: Connection, session_id: UUID, token: UUID):
    with _lock:
        history = _changes.get(session_id)
        change = history[-1] if history else None
    if not change or change.token != token:
        raise HTTPException(409, "This timeline action is no longer available to undo.")
    try:
        with conn.transaction():
            _restore(conn, change)
            restored = _revision(conn, change.project)
    except IntegrityError:
        raise HTTPException(409, "The original project data has changed. Cannot undo this action.") from None
    with _lock:
        if history and history[-1] is change:
            history.pop()
            # Restoring a row changes its PostgreSQL version. Only reconnect the
            # preceding action if no other writer intervened between the two.
            for previous in reversed(history):
                if previous.project == change.project:
                    if previous.revision == change.order:
                        previous.revision = restored
                    break
