"""Truy vấn và quy tắc của lần gửi (task 04)."""

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from psycopg.errors import UniqueViolation

from app.core.db import Connection
from app.projects import drawings_with_current_index, project_not_found
from app.submissions.revision import IndexExhausted, IndexMode, index_to_send, next_index
from app.submissions.schemas import SubmissionCreate, SubmissionDone, SubmissionNoteUpdate, SubmissionUpdate, TeamCreate

_SUBMISSIONS = """
SELECT s.submission_id, s.project_id, p.project_name, s.versand_nr, s.submission_date,
       s.duration_days, s.subject, s.note, s.extra_notes, s.status, s.format, s.channel, s.additional_cost, s.overtime,
       s.overtime_hours,
       s.extra_charge_id,
       s.team_id, assigned.team_ids, assigned.team_name, assigned.team_names,
       EXISTS (SELECT 1 FROM collecting_hours_files h WHERE h.submission_id = s.submission_id)
           AS has_collecting_hours,
       (SELECT count(*) FROM submission_items i WHERE i.submission_id = s.submission_id) AS drawing_count
FROM submissions s
JOIN projects p USING (project_id)
CROSS JOIN LATERAL (
    SELECT coalesce(array_agg(t.team_id ORDER BY t.team_id), '{}'::bigint[]) AS team_ids,
           string_agg(t.team_name, ' · ' ORDER BY t.team_id) AS team_name,
           coalesce(json_object_agg(t.team_id, t.team_name), '{}'::json) AS team_names
    FROM teams t
    WHERE t.team_id = s.team_id OR t.team_id IN (
        SELECT x.team_id FROM submission_extra_teams x WHERE x.submission_id = s.submission_id
    )
) assigned
"""


def list_teams(conn: Connection) -> list[dict[str, Any]]:
    return conn.execute("SELECT team_id, team_name FROM teams ORDER BY team_id").fetchall()


def create_team(conn: Connection, data: TeamCreate) -> dict[str, Any]:
    try:
        return conn.execute(
            "INSERT INTO teams (team_name) VALUES (%s) RETURNING team_id, team_name",
            (data.team_name,),
        ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, f"Team '{data.team_name}' already exists.") from None


def _validate_teams(
    conn: Connection, data: SubmissionCreate | SubmissionUpdate | SubmissionNoteUpdate, drawing_ids: list[int]
) -> list[int]:
    legacy = getattr(data, "team_id", None)
    ids = data.team_ids if data.team_ids is not None else ([legacy] if legacy else [])
    if len(ids) != len(set(ids)) or (legacy and legacy not in ids):
        raise HTTPException(422, "Select each team only once and use a consistent team list.")
    if ids:
        found = {r["team_id"] for r in conn.execute("SELECT team_id FROM teams WHERE team_id=ANY(%s)", (ids,))}
        if missing := set(ids) - found:
            raise HTTPException(422, f"Team {min(missing)} was not found.")
    owners = data.drawing_teams
    if not set(owners.values()) <= set(ids) or not owners.keys() <= set(drawing_ids):
        raise HTTPException(422, "Assignments must use selected drawings and teams.")
    if len(ids) > 1 and owners.keys() != set(drawing_ids):
        raise HTTPException(422, "Choose a team for every selected drawing.")
    return sorted(ids)


def _set_extra_teams(conn: Connection, sid: int, ids: list[int]) -> None:
    conn.execute("DELETE FROM submission_extra_teams WHERE submission_id=%s", (sid,))
    if ids:
        conn.execute(
            "INSERT INTO submission_extra_teams (submission_id, team_id) SELECT %s, unnest(%s::bigint[])",
            (sid, ids),
        )


def _insert_items(conn: Connection, sid: int, indexes: dict[int, str], owners: dict[int, int]) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO submission_items (submission_id, drawing_id, revision_index, assigned_team_id)"
            " VALUES (%s, %s, %s, %s)",
            [(sid, drawing_id, index, owners.get(drawing_id)) for drawing_id, index in indexes.items()],
        )


def with_next_index(drawings: list[dict[str, Any]], index_mode: IndexMode = "alphabetic") -> list[dict[str, Any]]:
    """Thêm `next_index` vào từng bản vẽ; None nếu bản vẽ đã hết chữ."""
    result = []
    for drawing in drawings:
        try:
            following = next_index(drawing["current_index"], index_mode)
        except IndexExhausted:
            following = None
        result.append(drawing | {"next_index": following})
    return result


def indexes_to_send(
    drawings: list[dict[str, Any]], revised_ids: set[int], index_mode: IndexMode = "alphabetic"
) -> dict[int, str]:
    """Index của từng bản vẽ trong lần gửi mới; 409 nếu bản vẽ cần sửa đã hết chữ."""
    result, exhausted = {}, []
    for drawing in drawings:
        try:
            result[drawing["drawing_id"]] = index_to_send(
                drawing["current_index"], drawing["drawing_id"] in revised_ids, index_mode
            )
        except IndexExhausted:
            exhausted.append(f"{drawing['drawing_code']} (currently '{drawing['current_index']}')")
    if exhausted:
        raise HTTPException(409, f"No index left after 'z' for drawings: {', '.join(exhausted)}.")
    return result


def next_versand_nr(conn: Connection, project_id: str) -> int:
    return conn.execute(
        "SELECT coalesce(max(versand_nr), 0) + 1 AS nr FROM submissions WHERE project_id = %s", (project_id,)
    ).fetchone()["nr"]


def versand_nr_for_date(conn: Connection, project_id: str, submission_date: date) -> int:
    return conn.execute(
        "SELECT count(*) + 1 AS nr FROM submissions"
        " WHERE project_id = %s AND submission_date <= %s",
        (project_id, submission_date),
    ).fetchone()["nr"]


def _renumber_submissions(conn: Connection, project_id: str, moved_id: int | list[int] | None = None) -> None:
    """Keep the saved order within a day. A rescheduled submission joins the end of its new day."""
    row = conn.execute(
        "SELECT coalesce(max(versand_nr), 0) AS max_nr, count(*) AS total"
        " FROM submissions WHERE project_id = %s",
        (project_id,),
    ).fetchone()
    if row["total"] == 0:
        return
    offset = row["max_nr"] + row["total"] + 1
    conn.execute(
        "UPDATE submissions SET versand_nr = versand_nr + %s WHERE project_id = %s",
        (offset, project_id),
    )
    conn.execute(
        "WITH ranked AS ("
        " SELECT submission_id, row_number() OVER (ORDER BY submission_date, submission_id = ANY(%s::bigint[]), versand_nr) AS nr"
        " FROM submissions WHERE project_id = %s"
        ") UPDATE submissions s SET versand_nr = ranked.nr"
        " FROM ranked WHERE s.submission_id = ranked.submission_id",
        (moved_id if isinstance(moved_id, list) else [moved_id], project_id),
    )


def list_submissions(
    conn: Connection,
    project_ids: list[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    order_by: str = "s.submission_date, s.project_id, s.versand_nr",
) -> list[dict[str, Any]]:
    """`order_by` chỉ nhận chuỗi cố định trong code, không lấy từ request."""
    conditions, params = [], {}
    if project_ids:
        conditions.append("s.project_id = ANY(%(project_ids)s)")
        params["project_ids"] = project_ids
    if date_from:
        conditions.append("s.submission_date >= %(date_from)s")
        params["date_from"] = date_from
    if date_to:
        conditions.append("s.submission_date <= %(date_to)s")
        params["date_to"] = date_to
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return conn.execute(f"{_SUBMISSIONS} {where} ORDER BY {order_by}", params).fetchall()


def list_project_items(conn: Connection, project_id: str) -> list[dict[str, Any]]:
    """Mọi ô của bảng DOCUMENTLIST: bản vẽ nào đi trong lần gửi nào, với index gì."""
    return conn.execute(
        "SELECT i.submission_id, i.drawing_id, i.revision_index"
        " FROM submission_items i JOIN submissions s USING (submission_id)"
        " WHERE s.project_id = %s ORDER BY i.submission_id, i.drawing_id",
        (project_id,),
    ).fetchall()


def submission_not_found(submission_id: int) -> HTTPException:
    return HTTPException(404, f"Submission {submission_id} was not found.")


def get_submission(conn: Connection, submission_id: int) -> dict[str, Any]:
    """Một lần gửi kèm danh sách bản vẽ và index."""
    submission = conn.execute(f"{_SUBMISSIONS} WHERE s.submission_id = %s", (submission_id,)).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    drawings = conn.execute(
        "SELECT d.drawing_id, d.drawing_code, d.drawing_name, d.section, i.revision_index, i.assigned_team_id"
        " FROM submission_items i JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE i.submission_id = %s ORDER BY d.drawing_id",
        (submission_id,),
    ).fetchall()
    owners = {d["drawing_id"]: d["assigned_team_id"] for d in drawings if d["assigned_team_id"] is not None}
    return submission | {"drawings": drawings, "drawing_teams": owners}


def mark_submission_done(conn: Connection, submission_id: int, data: SubmissionDone) -> list[dict[str, Any]]:
    """Assign the next sent number without changing dates, item ownership or other days."""
    today = datetime.now(timezone(timedelta(minutes=data.utc_offset_minutes))).date()
    with conn.transaction():
        target = conn.execute(
            "SELECT project_id FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if target is None or not _lock_project(conn, target["project_id"]):
            raise submission_not_found(submission_id)
        project_id = target["project_id"]
        rows = list_submissions(conn, [project_id], today, today)
        ids = [s["submission_id"] for s in rows]
        if submission_id not in ids or ids != data.expected_ids:
            raise HTTPException(409, "Today's submissions have changed. Refresh the timeline and try again.")
        done = set(data.done_ids)
        if submission_id in done or not done.issubset(ids) or len(done) != len(data.done_ids):
            raise HTTPException(422, "Invalid completed submissions for this project and date.")

        # Stable order for both previously completed and pending submissions.
        ordered = [sid for sid in ids if sid in done] + [submission_id]
        ordered.extend(sid for sid in ids if sid not in done and sid != submission_id)
        changes = [(sid, row["versand_nr"]) for sid, row in zip(ordered, rows) if sid != row["submission_id"]]
        if changes:
            changed_ids, numbers = zip(*changes)
            # Free only the affected slots before assigning their new owners (unique per project).
            conn.execute(
                "UPDATE submissions SET versand_nr = versand_nr + "
                "(SELECT max(versand_nr) FROM submissions WHERE project_id = %s) "
                "WHERE project_id = %s AND submission_id = ANY(%s)",
                (project_id, project_id, list(changed_ids)),
            )
            conn.execute(
                "UPDATE submissions s SET versand_nr = v.nr "
                "FROM unnest(%s::bigint[], %s::integer[]) AS v(id, nr) "
                "WHERE s.project_id = %s AND s.submission_id = v.id",
                (list(changed_ids), list(numbers), project_id),
            )
            return list_submissions(conn, [project_id], today, today)
        return rows


def update_submission_duration(
    conn: Connection, submission_id: int, duration_days: int, anchor: str = "start"
) -> dict[str, Any]:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id, duration_days FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        moved_id = None
        if anchor == "start":
            if duration_days != found["duration_days"]:
                moved_id = submission_id
            conn.execute(
                "UPDATE submissions SET submission_date = submission_date + (%s - duration_days),"
                " duration_days = %s WHERE submission_id = %s",
                (duration_days, duration_days, submission_id),
            )
        else:
            conn.execute(
                "UPDATE submissions SET duration_days = %s WHERE submission_id = %s",
                (duration_days, submission_id),
            )
        _renumber_submissions(conn, found["project_id"], moved_id)
        return conn.execute(
            f"{_SUBMISSIONS} WHERE s.submission_id = %s", (submission_id,)
        ).fetchone()


def shift_dates(conn: Connection, shifts: dict[str, dict[int, date]], days: int):
    with conn.transaction():
        ids = []
        for pid in sorted(shifts):
            dates = shifts[pid]
            if not _lock_project(conn, pid):
                raise HTTPException(409, "Project no longer available.")
            updated = conn.execute(
                "UPDATE submissions s SET submission_date=s.submission_date+%s::integer "
                "FROM unnest(%s::bigint[], %s::date[]) AS old(id, day) "
                "WHERE s.project_id=%s AND s.submission_id=old.id AND s.submission_date=old.day",
                (days, list(dates), list(dates.values()), pid),
            )
            if updated.rowcount != len(dates):
                raise HTTPException(409, "Selection has changed. Refresh the timeline and try again.")
            _renumber_submissions(conn, pid, list(dates))
            ids.extend(dates)
        return conn.execute(f"{_SUBMISSIONS} WHERE s.submission_id=ANY(%s)", (ids,)).fetchall()


def update_submission_date(conn: Connection, submission_id: int, submission_date: date) -> dict[str, Any]:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id, submission_date FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        conn.execute(
            "UPDATE submissions SET submission_date = %s WHERE submission_id = %s",
            (submission_date, submission_id),
        )
        moved_id = submission_id if submission_date != found["submission_date"] else None
        _renumber_submissions(conn, found["project_id"], moved_id)
        return conn.execute(
            f"{_SUBMISSIONS} WHERE s.submission_id = %s", (submission_id,)
        ).fetchone()


def update_submission(
    conn: Connection, submission_id: int, data: SubmissionUpdate | SubmissionNoteUpdate
) -> dict[str, Any]:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id, submission_date FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        if isinstance(data, SubmissionNoteUpdate):
            # Updating notes and teams must never recalculate imported revision indexes.
            if data.team_ids is not None or data.drawing_teams:
                drawing_ids = [r["drawing_id"] for r in conn.execute(
                    "SELECT drawing_id FROM submission_items WHERE submission_id=%s", (submission_id,)
                )]
                ids = _validate_teams(conn, data, drawing_ids)
                _set_extra_teams(conn, submission_id, ids[1:])
                conn.execute("UPDATE submissions SET team_id=%s WHERE submission_id=%s",
                             (ids[0] if ids else None, submission_id))
                with conn.cursor() as cursor:
                    cursor.executemany(
                        "UPDATE submission_items SET assigned_team_id=%s WHERE submission_id=%s AND drawing_id=%s",
                        [(data.drawing_teams[d] if len(ids) > 1 else None, submission_id, d) for d in drawing_ids],
                    )
            conn.execute("UPDATE submissions SET note = %s, extra_notes = COALESCE(%s, extra_notes)"
                         " WHERE submission_id = %s", (data.note, data.extra_notes, submission_id))
            return get_submission(conn, submission_id)
        if data.team_ids is None and conn.execute(
            "SELECT 1 FROM submission_extra_teams WHERE submission_id=%s", (submission_id,)
        ).fetchone():
            raise HTTPException(422, "Include the full team list when editing a shared submission.")
        ids = _validate_teams(conn, data, data.drawing_ids)
        _set_extra_teams(conn, submission_id, ids[1:])
        conn.execute(
            "UPDATE submissions SET submission_date = %s, subject = %s, note = COALESCE(%s, note), status = %s,"
            " extra_notes = COALESCE(%s, extra_notes),"
            " additional_cost = %s, extra_charge_id = %s, overtime = %s, overtime_hours = %s,"
            " team_id = %s WHERE submission_id = %s",
            (
                data.submission_date,
                data.subject,
                data.note,
                data.status,
                data.extra_notes,
                data.additional_cost,
                data.extra_charge_id,
                data.overtime,
                data.overtime_hours,
                ids[0] if ids else None,
                submission_id,
            ),
        )
        moved_id = submission_id if data.submission_date != found["submission_date"] else None
        _renumber_submissions(conn, found["project_id"], moved_id)
        position = conn.execute(
            "SELECT submission_date, versand_nr FROM submissions WHERE submission_id = %s",
            (submission_id,),
        ).fetchone()
        drawings = drawings_with_current_index(
            conn,
            found["project_id"],
            data.drawing_ids,
            before_date=position["submission_date"],
            before_submission_nr=position["versand_nr"],
        )
        indexes = indexes_to_send(drawings, set(data.revised_ids), data.index_mode)
        conn.execute("DELETE FROM submission_items WHERE submission_id = %s", (submission_id,))
        _insert_items(conn, submission_id, indexes, data.drawing_teams if len(ids) > 1 else {})
        return get_submission(conn, submission_id)


def _lock_project(conn: Connection, project_id: str) -> bool:
    """Khoá dòng dự án: thay đổi lần gửi của cùng dự án chạy lần lượt, nên Versand Nr và index
    luôn tính trên dữ liệu đã commit. NO KEY không chặn kiểm tra khoá ngoại. False nếu không có dự án.
    """
    query = "SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE"
    return conn.execute(query, (project_id,)).fetchone() is not None


def delete_submission(conn: Connection, submission_id: int) -> None:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        conn.execute("DELETE FROM submissions WHERE submission_id = %s", (submission_id,))
        _renumber_submissions(conn, found["project_id"])


def duplicate_submission(conn: Connection, submission_id: int) -> dict[str, Any]:
    """Clone the submission except for Extra charges, Overtime, and imported hours."""
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        source = get_submission(conn, submission_id)
        duplicate_id = conn.execute(
            "INSERT INTO submissions"
            " (project_id, versand_nr, submission_date, duration_days, subject, note, extra_notes, status, format, channel,"
            " additional_cost, extra_charge_id, overtime, overtime_hours, team_id)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, NULL, FALSE, NULL, %s)"
            " RETURNING submission_id",
            (
                source["project_id"],
                next_versand_nr(conn, source["project_id"]),
                source["submission_date"],
                source["duration_days"],
                source["subject"],
                source["note"],
                source["extra_notes"],
                source["status"],
                source["format"],
                source["channel"],
                source["team_id"],
            ),
        ).fetchone()["submission_id"]
        _set_extra_teams(conn, duplicate_id, [t for t in source["team_ids"] if t != source["team_id"]])
        _insert_items(conn, duplicate_id, {d["drawing_id"]: d["revision_index"] for d in source["drawings"]},
                      source["drawing_teams"])
        _renumber_submissions(conn, source["project_id"])
        return get_submission(conn, duplicate_id)


def delete_item(conn: Connection, submission_id: int, drawing_id: int) -> None:
    """Gỡ một bản vẽ khỏi lần gửi; gỡ bản vẽ cuối cùng thì xoá luôn lần gửi."""
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        removed = conn.execute(
            "DELETE FROM submission_items WHERE submission_id = %s AND drawing_id = %s",
            (submission_id, drawing_id),
        )
        if removed.rowcount == 0:
            raise HTTPException(404, f"Drawing {drawing_id} is not in submission {submission_id}.")
        deleted = conn.execute(
            "DELETE FROM submissions s WHERE s.submission_id = %s"
            " AND NOT EXISTS (SELECT 1 FROM submission_items i WHERE i.submission_id = s.submission_id)",
            (submission_id,),
        )
        if deleted.rowcount:
            _renumber_submissions(conn, found["project_id"])


def update_item_index(
    conn: Connection, submission_id: int, drawing_id: int, revision_index: str
) -> dict[str, Any]:
    """Sửa index của một bản vẽ trong lần gửi đã có (ví dụ gõ nhầm trên sheet)."""
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM submissions WHERE submission_id = %s", (submission_id,)
        ).fetchone()
        if found is None:
            raise submission_not_found(submission_id)
        _lock_project(conn, found["project_id"])
        updated = conn.execute(
            "UPDATE submission_items SET revision_index = %s"
            " WHERE submission_id = %s AND drawing_id = %s"
            " RETURNING submission_id, drawing_id, revision_index",
            (revision_index, submission_id, drawing_id),
        ).fetchone()
        if updated is None:
            raise HTTPException(404, f"Drawing {drawing_id} is not in submission {submission_id}.")
        return updated


def create_submission(conn: Connection, project_id: str, data: SubmissionCreate) -> dict[str, Any]:
    # Transaction riêng, commit ngay ở cuối khối: khoá được nhả trong chính thread đang giữ nó,
    # không phải chờ FastAPI dọn dependency.
    with conn.transaction():
        if not _lock_project(conn, project_id):
            raise project_not_found(project_id)
        ids = _validate_teams(conn, data, data.drawing_ids)

        drawings = drawings_with_current_index(
            conn, project_id, data.drawing_ids, before_date=data.submission_date
        )
        indexes = indexes_to_send(drawings, set(data.revised_ids), data.index_mode)
        submission_id = conn.execute(
            "INSERT INTO submissions"
            " (project_id, versand_nr, submission_date, subject, note, extra_notes, status, format, channel, additional_cost,"
            " extra_charge_id, overtime, overtime_hours, team_id)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING submission_id",
            (
                project_id,
                next_versand_nr(conn, project_id),
                data.submission_date,
                data.subject,
                data.note,
                data.extra_notes,
                data.status,
                data.format,
                data.channel,
                data.additional_cost,
                data.extra_charge_id,
                data.overtime,
                data.overtime_hours,
                ids[0] if ids else None,
            ),
        ).fetchone()["submission_id"]
        if len(ids) > 1:
            _set_extra_teams(conn, submission_id, ids[1:])
        _insert_items(conn, submission_id, indexes, data.drawing_teams if len(ids) > 1 else {})
        _renumber_submissions(conn, project_id)
        return get_submission(conn, submission_id)
