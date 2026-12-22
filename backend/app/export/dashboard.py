"""Project charts. Count a drawing once and hours once per submission."""

from collections import Counter
from collections.abc import Iterable
from decimal import Decimal

from psycopg.rows import DictRow
from pydantic import BaseModel

from app.core.db import Connection
from app.export.bills import collected_hours, hours_file
from app.projects import project_not_found


class TeamShare(BaseModel):
    team_id: int | None
    team_name: str | None
    drawing_count: int
    submission_count: int


class HourTotals(BaseModel):
    nt_hours: float
    ot_hours: float
    pending_nt: int
    unreadable_nt: int
    pending_ot: int


class ProjectDashboard(HourTotals):
    teams: list[TeamShare]
    status: dict[str, int]
    unsubmitted: int


def _sum_hours(submissions: Iterable[DictRow]) -> HourTotals:
    nt = ot = Decimal(0)
    pending_nt = unreadable_nt = pending_ot = 0
    for row in submissions:
        if row["overtime"]:
            if row["overtime_hours"] is None:
                pending_ot += 1
            else:
                ot += row["overtime_hours"]
        if not row["additional_cost"]:
            continue
        if not row["file_extension"]:
            pending_nt += 1
            continue
        path = hours_file(row["submission_id"], row["file_extension"])
        try:
            stat = path.stat()
            nt += collected_hours(path, stat.st_mtime_ns, stat.st_size, row["extra_charge_id"])
        except Exception:
            # Invalid or missing Excel files must not hide valid hours or other charts.
            unreadable_nt += 1

    return HourTotals(
        nt_hours=float(nt), ot_hours=float(ot),
        pending_nt=pending_nt, unreadable_nt=unreadable_nt, pending_ot=pending_ot,
    )


def all_project_hours(conn: Connection) -> HourTotals:
    # Read only hour-bearing submissions, without joining drawings or loading each project.
    rows = conn.execute(
        """
        SELECT s.submission_id, s.additional_cost, s.extra_charge_id, h.file_extension, s.overtime, s.overtime_hours
        FROM submissions s
        LEFT JOIN collecting_hours_files h USING (submission_id)
        WHERE s.additional_cost OR s.overtime
        """
    )
    return _sum_hours(rows)


def project_dashboard(conn: Connection, project_id: str) -> ProjectDashboard:
    # Use the same highest Versand Nr as the Status column in Edit Planliste.
    groups = conn.execute(
        """
        SELECT latest.team_id, count(latest.status) AS drawing_count,
               count(*) FILTER (WHERE latest.status = 'V') AS "V",
               count(*) FILTER (WHERE latest.status = 'P') AS "P",
               count(*) FILTER (WHERE latest.status = 'F') AS "F",
               count(d.drawing_id) FILTER (WHERE latest.status IS NULL) AS unsubmitted
        FROM projects p
        LEFT JOIN drawings d USING (project_id)
        LEFT JOIN LATERAL (
            SELECT s.status, COALESCE(i.assigned_team_id, s.team_id) AS team_id FROM submission_items i
            JOIN submissions s USING (submission_id)
            WHERE i.drawing_id = d.drawing_id AND s.project_id = p.project_id
            ORDER BY s.versand_nr DESC LIMIT 1
        ) latest ON true
        WHERE p.project_id = %s
        GROUP BY p.project_id, latest.team_id
        """, (project_id,),
    ).fetchall()
    if not groups:
        raise project_not_found(project_id)

    submissions = conn.execute(
        """
        SELECT s.submission_id, s.additional_cost, s.extra_charge_id, h.file_extension, s.overtime, s.overtime_hours,
               s.team_id, t.team_name
        FROM submissions s
        LEFT JOIN collecting_hours_files h USING (submission_id)
        LEFT JOIN teams t USING (team_id)
        WHERE s.project_id = %s
        ORDER BY s.team_id NULLS LAST
        """, (project_id,),
    ).fetchall()
    # Count submissions independently of the drawings they contain, including empty sends.
    team_submissions = Counter((s["team_id"], s["team_name"]) for s in submissions)
    # Count each collaborating team once without multiplying the project's hours.
    for row in conn.execute(
        "SELECT t.team_id, t.team_name, count(*) AS n FROM submission_extra_teams x "
        "JOIN submissions s USING (submission_id) JOIN teams t ON t.team_id=x.team_id "
        "WHERE s.project_id=%s GROUP BY t.team_id ORDER BY t.team_id", (project_id,),
    ):
        team_submissions[row["team_id"], row["team_name"]] += row["n"]
    team_drawings = {group["team_id"]: group["drawing_count"] for group in groups}
    return ProjectDashboard(
        teams=[
            TeamShare(team_id=team_id, team_name=name, drawing_count=team_drawings.get(team_id, 0),
                      submission_count=count)
            for (team_id, name), count in team_submissions.items()
        ],
        unsubmitted=sum(group["unsubmitted"] for group in groups),
        status={code: sum(group[code] for group in groups) for code in ("V", "P", "F")},
        **_sum_hours(submissions).model_dump(),
    )
