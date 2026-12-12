"""Truy vấn dự án và bản vẽ."""

from typing import Any

from fastapi import HTTPException

from app.core.db import Connection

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


def get_project(conn: Connection, project_id: str) -> dict[str, Any]:
    """Một dự án kèm danh sách bản vẽ."""
    project = conn.execute(f"{_PROJECTS} WHERE p.project_id = %s", (project_id,)).fetchone()
    if project is None:
        raise project_not_found(project_id)
    return project | {"drawings": drawings_with_current_index(conn, project_id)}


def require_project(conn: Connection, project_id: str) -> None:
    if conn.execute("SELECT 1 FROM projects WHERE project_id = %s", (project_id,)).fetchone() is None:
        raise project_not_found(project_id)


def project_not_found(project_id: str) -> HTTPException:
    return HTTPException(404, f"Project {project_id} was not found.")


def drawings_with_current_index(
    conn: Connection, project_id: str | None, drawing_ids: list[int] | None = None
) -> list[dict[str, Any]]:
    """Bản vẽ của dự án theo thứ tự nạp, tức thứ tự trong file (các nhóm `section` nằm liền nhau).
    `project_id` là None thì lấy bản vẽ của mọi dự án, xếp theo dự án.

    `current_index` là index ở lần gửi có Versand Nr lớn nhất chứa bản vẽ đó.
    Truyền `drawing_ids` thì chỉ lấy các bản vẽ đó, và báo 422 nếu có id không thuộc dự án.
    """
    query = """
    SELECT d.drawing_id, d.project_id, d.drawing_code, d.drawing_name, d.section,
           latest.revision_index AS current_index, latest.versand_nr AS last_versand_nr
    FROM drawings d
    LEFT JOIN LATERAL (
        SELECT i.revision_index, s.versand_nr
        FROM submission_items i
        JOIN submissions s ON s.submission_id = i.submission_id
        WHERE i.drawing_id = d.drawing_id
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
    rows = conn.execute(query, {"project_id": project_id, "drawing_ids": drawing_ids}).fetchall()

    if drawing_ids is not None:
        unknown = sorted(set(drawing_ids) - {row["drawing_id"] for row in rows})
        if unknown:
            listed = ", ".join(map(str, unknown))
            raise HTTPException(422, f"Drawings not in project {project_id}: id {listed}.")
    return rows
