"""Truy vấn dự án và bản vẽ."""

from datetime import date
from typing import Any

from fastapi import HTTPException
from psycopg.errors import UniqueViolation

from app.core.db import Connection
from app.projects.schemas import DrawingCreate, DrawingUpdate

_PROJECTS = """
SELECT p.project_id, p.project_name, p.start_date, p.recipient,
       (SELECT count(*) FROM drawings d WHERE d.project_id = p.project_id) AS drawing_count,
       (SELECT count(*) FROM submissions s WHERE s.project_id = p.project_id) AS submission_count,
       (SELECT json_build_object('submission_id', s.submission_id, 'versand_nr', s.versand_nr,
                                 'submission_date', s.submission_date, 'status', s.status)
        FROM submissions s WHERE s.project_id = p.project_id
        ORDER BY s.versand_nr DESC LIMIT 1) AS last_submission
FROM projects p
"""


def list_projects(conn: Connection) -> list[dict[str, Any]]:
    return conn.execute(f"{_PROJECTS} ORDER BY p.project_id").fetchall()


def get_project(
    conn: Connection, project_id: str, before_submission_id: int | None = None
) -> dict[str, Any]:
    """Một dự án kèm danh sách bản vẽ."""
    project = conn.execute(f"{_PROJECTS} WHERE p.project_id = %s", (project_id,)).fetchone()
    if project is None:
        raise project_not_found(project_id)
    before_date = None
    before_nr = None
    if before_submission_id is not None:
        boundary = conn.execute(
            "SELECT submission_date, versand_nr FROM submissions"
            " WHERE project_id = %s AND submission_id = %s",
            (project_id, before_submission_id),
        ).fetchone()
        if boundary is None:
            raise HTTPException(404, f"Submission {before_submission_id} was not found in this project.")
        before_date = boundary["submission_date"]
        before_nr = boundary["versand_nr"]
    return project | {
        "drawings": drawings_with_current_index(
            conn, project_id, before_date=before_date, before_submission_nr=before_nr
        )
    }


def require_project(conn: Connection, project_id: str) -> None:
    if conn.execute("SELECT 1 FROM projects WHERE project_id = %s", (project_id,)).fetchone() is None:
        raise project_not_found(project_id)


def create_drawing(conn: Connection, project_id: str, data: DrawingCreate) -> dict[str, Any]:
    try:
        with conn.transaction():
            if not conn.execute(
                "SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE", (project_id,)
            ).fetchone():
                raise project_not_found(project_id)
            return conn.execute(
                "INSERT INTO drawings (project_id, drawing_code, drawing_name, section)"
                " VALUES (%s, %s, %s, %s)"
                " RETURNING drawing_id, drawing_code, drawing_name, section",
                (project_id, data.drawing_code, data.drawing_name, data.section),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, f"Drawing code '{data.drawing_code}' already exists in this project.") from None


def update_drawing(conn: Connection, drawing_id: int, data: DrawingUpdate) -> dict[str, Any]:
    try:
        with conn.transaction():
            found = conn.execute(
                "SELECT project_id FROM drawings WHERE drawing_id = %s", (drawing_id,)
            ).fetchone()
            if found is None:
                raise HTTPException(404, f"Drawing {drawing_id} was not found.")
            conn.execute(
                "SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE",
                (found["project_id"],),
            )
            return conn.execute(
                "UPDATE drawings SET drawing_code = %s, drawing_name = %s, section = %s"
                " WHERE drawing_id = %s"
                " RETURNING drawing_id, drawing_code, drawing_name, section",
                (data.drawing_code, data.drawing_name, data.section, drawing_id),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, f"Drawing code '{data.drawing_code}' already exists in this project.") from None


def delete_drawing(conn: Connection, drawing_id: int) -> None:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id, drawing_code FROM drawings WHERE drawing_id = %s", (drawing_id,)
        ).fetchone()
        if found is None:
            raise HTTPException(404, f"Drawing {drawing_id} was not found.")
        conn.execute(
            "SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE",
            (found["project_id"],),
        )
        sent_count = conn.execute(
            "SELECT count(DISTINCT submission_id) AS count FROM submission_items"
            " WHERE drawing_id = %s",
            (drawing_id,),
        ).fetchone()["count"]
        if sent_count:
            raise HTTPException(
                409,
                f"Drawing '{found['drawing_code']}' appears in {sent_count} submission(s) and cannot be deleted.",
            )
        conn.execute("DELETE FROM drawings WHERE drawing_id = %s", (drawing_id,))


def project_not_found(project_id: str) -> HTTPException:
    return HTTPException(404, f"Project {project_id} was not found.")


def drawings_with_current_index(
    conn: Connection,
    project_id: str | None,
    drawing_ids: list[int] | None = None,
    before_date: date | None = None,
    before_submission_nr: int | None = None,
) -> list[dict[str, Any]]:
    """Bản vẽ của dự án theo thứ tự nạp, tức thứ tự trong file (các nhóm `section` nằm liền nhau).
    `project_id` là None thì lấy bản vẽ của mọi dự án, xếp theo dự án.

    `current_index` là index ở lần gửi có Versand Nr lớn nhất chứa bản vẽ đó.
    Truyền `drawing_ids` thì chỉ lấy các bản vẽ đó, và báo 422 nếu có id không thuộc dự án.
    """
    if before_submission_nr is not None:
        latest_date_condition = (
            " AND (s.submission_date < %(before_date)s"
            " OR (s.submission_date = %(before_date)s AND s.versand_nr < %(before_nr)s))"
        )
    else:
        latest_date_condition = " AND s.submission_date <= %(before_date)s" if before_date is not None else ""
    query = f"""
    SELECT d.drawing_id, d.project_id, d.drawing_code, d.drawing_name, d.section,
           latest.revision_index AS current_index, latest.versand_nr AS last_versand_nr
    FROM drawings d
    LEFT JOIN LATERAL (
        SELECT i.revision_index, s.versand_nr
        FROM submission_items i
        JOIN submissions s ON s.submission_id = i.submission_id
        WHERE i.drawing_id = d.drawing_id{latest_date_condition}
        ORDER BY s.versand_nr DESC
        LIMIT 1
    ) latest ON true
    """
    conditions = []
    if project_id is not None:
        conditions.append("d.project_id = %(project_id)s")
    if drawing_ids is not None:
        conditions.append("d.drawing_id = ANY(%(drawing_ids)s)")
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY d.project_id, d.drawing_id"
    params = {"project_id": project_id, "drawing_ids": drawing_ids}
    if before_date is not None:
        params["before_date"] = before_date
    if before_submission_nr is not None:
        params["before_nr"] = before_submission_nr
    rows = conn.execute(query, params).fetchall()

    if drawing_ids is not None:
        unknown = sorted(set(drawing_ids) - {row["drawing_id"] for row in rows})
        if unknown:
            listed = ", ".join(map(str, unknown))
            raise HTTPException(422, f"Drawings not in project {project_id}: id {listed}.")
    return rows
