"""Truy vấn dự án và bản vẽ."""

from datetime import date
from typing import Any

from fastapi import HTTPException
from psycopg.errors import UniqueViolation

from app.core.db import Connection
from app.projects.template_sources import estimate_file, estimated_count, remember_sources
from app.projects.schemas import DrawingCreate, DrawingUpdate, SectionCreate, SectionUpdate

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
    # Dự án mới nằm sau dự án cũ; project_id để giữ thứ tự ổn định cho dữ liệu cũ.
    projects = conn.execute(f"{_PROJECTS} ORDER BY p.created_at, p.project_id").fetchall()
    for project in projects:
        project["estimated_drawing_count"] = estimated_count(project["project_id"])
    return projects


def set_estimated_count(conn: Connection, project_id: str, count: int) -> None:
    # Serialize confirmations with each other and with project deletion.
    if conn.execute(
        "SELECT 1 FROM projects WHERE project_id = %s FOR UPDATE", (project_id,)
    ).fetchone() is None:
        raise project_not_found(project_id)
    path = estimate_file(project_id)
    if path.exists():
        raise HTTPException(409, "This project already has a fixed drawing estimate.")
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(".tmp")
    pending.write_text(str(count), encoding="ascii")
    pending.replace(path)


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
        "has_original_planliste": remember_sources(conn, project_id),
        "estimated_drawing_count": estimated_count(project_id),
        "drawings": drawings_with_current_index(
            conn, project_id, before_date=before_date, before_submission_nr=before_nr
        ),
        "sections": conn.execute(
            "SELECT section_id, name, sort_order FROM drawing_sections"
            " WHERE project_id = %s ORDER BY sort_order, section_id",
            (project_id,),
        ).fetchall(),
    }


def require_project(conn: Connection, project_id: str) -> None:
    if conn.execute("SELECT 1 FROM projects WHERE project_id = %s", (project_id,)).fetchone() is None:
        raise project_not_found(project_id)


def _lock_project(conn: Connection, project_id: str) -> None:
    """Khoá dự án trong lúc sửa thứ tự, để hai request cùng lúc không đè lên nhau."""
    if not conn.execute(
        "SELECT 1 FROM projects WHERE project_id = %s FOR NO KEY UPDATE", (project_id,)
    ).fetchone():
        raise project_not_found(project_id)
    remember_sources(conn, project_id, before_edit=True)


_SHEET_ROWS = """
    SELECT 'drawing' AS kind, drawing_id AS id, sort_order
    FROM drawings WHERE project_id = %(project_id)s
    UNION ALL
    SELECT 'section', section_id, sort_order
    FROM drawing_sections WHERE project_id = %(project_id)s
"""


def _normalize_sheet_order(
    conn: Connection,
    project_id: str,
    *,
    after_drawing_id: int | None = None,
    after_section_id: int | None = None,
) -> int | None:
    """Đánh số lại cả bảng trong một truy vấn, chừa một chỗ nếu có dòng mốc."""
    row = conn.execute(
        f"""
        WITH numbered AS (
            SELECT kind, id, row_number() OVER (ORDER BY sort_order, kind DESC, id) AS num
            FROM ({_SHEET_ROWS}) AS sheet
        ), gap AS (
            SELECT num + 1 AS position FROM numbered
            WHERE (kind = 'drawing' AND id = %(drawing_id)s)
               OR (kind = 'section' AND id = %(section_id)s)
        ), positions AS (
            SELECT kind, id, CASE WHEN num >= (SELECT position FROM gap)
                                  THEN num + 1 ELSE num END AS new_order
            FROM numbered
        ), updated_drawings AS (
            UPDATE drawings d SET sort_order = p.new_order
            FROM positions p
            WHERE p.kind = 'drawing' AND d.drawing_id = p.id AND d.sort_order <> p.new_order
        ), updated_sections AS (
            UPDATE drawing_sections s SET sort_order = p.new_order
            FROM positions p
            WHERE p.kind = 'section' AND s.section_id = p.id AND s.sort_order <> p.new_order
        )
        SELECT position FROM gap
        """,
        {"project_id": project_id, "drawing_id": after_drawing_id, "section_id": after_section_id},
    ).fetchone()
    if row is not None:
        return row["position"]
    if after_section_id is not None:
        raise HTTPException(422, f"Section {after_section_id} is not in project {project_id}.")
    if after_drawing_id is not None:
        raise HTTPException(422, f"Drawing {after_drawing_id} is not in project {project_id}.")
    return None


def _last_position(conn: Connection, project_id: str) -> int:
    return conn.execute(
        """
        SELECT GREATEST(
            (SELECT COALESCE(MAX(sort_order), 0) FROM drawings WHERE project_id = %(project_id)s),
            (SELECT COALESCE(MAX(sort_order), 0) FROM drawing_sections WHERE project_id = %(project_id)s)
        ) AS last
        """,
        {"project_id": project_id},
    ).fetchone()["last"]


def _refresh_sections(conn: Connection, project_id: str) -> None:
    """Bản vẽ thuộc dòng tiêu đề gần nhất phía trên nó, giống cách Excel hiển thị."""
    conn.execute(
        """
        WITH assigned AS (
            SELECT d.drawing_id, (
                SELECT s.name
                FROM drawing_sections s
                WHERE s.project_id = d.project_id AND s.sort_order < d.sort_order
                ORDER BY s.sort_order DESC
                LIMIT 1
            ) AS section
            FROM drawings d
            WHERE d.project_id = %s
        )
        UPDATE drawings d SET section = a.section
        FROM assigned a
        WHERE d.drawing_id = a.drawing_id AND d.section IS DISTINCT FROM a.section
        """,
        (project_id,),
    )


def create_drawing(conn: Connection, project_id: str, data: DrawingCreate) -> dict[str, Any]:
    try:
        with conn.transaction():
            _lock_project(conn, project_id)
            if data.after_drawing_id is None and data.after_section_id is None:
                sort_order = _last_position(conn, project_id) + 1
            else:
                sort_order = _normalize_sheet_order(
                    conn,
                    project_id,
                    after_drawing_id=data.after_drawing_id,
                    after_section_id=data.after_section_id,
                )
            drawing_id = conn.execute(
                "INSERT INTO drawings (project_id, drawing_code, drawing_name, sort_order)"
                " VALUES (%s, %s, %s, %s)"
                " RETURNING drawing_id",
                (project_id, data.drawing_code, data.drawing_name, sort_order),
            ).fetchone()["drawing_id"]
            _refresh_sections(conn, project_id)
            return conn.execute(
                "SELECT drawing_id, drawing_code, drawing_name, section"
                " FROM drawings WHERE drawing_id = %s",
                (drawing_id,),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, f"Drawing code '{data.drawing_code}' already exists in this project.") from None


def move_drawing(conn: Connection, drawing_id: int, direction: str) -> None:
    """Đổi chỗ với bản vẽ liền trước/sau trong cùng block."""
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM drawings WHERE drawing_id = %s", (drawing_id,)
        ).fetchone()
        if found is None:
            raise HTTPException(404, f"Drawing {drawing_id} was not found.")
        project_id = found["project_id"]
        _lock_project(conn, project_id)
        _normalize_sheet_order(conn, project_id)
        rows = conn.execute(
            f"{_SHEET_ROWS} ORDER BY sort_order, kind DESC, id", {"project_id": project_id}
        ).fetchall()
        index = next(
            position
            for position, row in enumerate(rows)
            if row["kind"] == "drawing" and row["id"] == drawing_id
        )
        neighbor_index = index - 1 if direction == "up" else index + 1
        if not 0 <= neighbor_index < len(rows):
            return
        neighbor = rows[neighbor_index]
        if neighbor["kind"] == "section":
            return  # Đầu/cuối block: tiêu đề nhóm chặn việc đổi chỗ
        current = conn.execute(
            "SELECT sort_order, section FROM drawings WHERE drawing_id = %s", (drawing_id,)
        ).fetchone()
        other = conn.execute(
            "SELECT sort_order, section FROM drawings WHERE drawing_id = %s", (neighbor["id"],)
        ).fetchone()
        if other["section"] != current["section"]:
            raise HTTPException(409, "Drawings can only be moved within the same block.")
        conn.execute(
            "UPDATE drawings SET sort_order = CASE drawing_id WHEN %s THEN %s ELSE %s END"
            " WHERE drawing_id IN (%s, %s)",
            (
                drawing_id,
                other["sort_order"],
                current["sort_order"],
                drawing_id,
                neighbor["id"],
            ),
        )


def update_drawing(conn: Connection, drawing_id: int, data: DrawingUpdate) -> dict[str, Any]:
    try:
        with conn.transaction():
            found = conn.execute(
                "SELECT project_id FROM drawings WHERE drawing_id = %s", (drawing_id,)
            ).fetchone()
            if found is None:
                raise HTTPException(404, f"Drawing {drawing_id} was not found.")
            _lock_project(conn, found["project_id"])
            return conn.execute(
                "UPDATE drawings SET drawing_code = %s, drawing_name = %s"
                " WHERE drawing_id = %s"
                " RETURNING drawing_id, drawing_code, drawing_name, section",
                (data.drawing_code, data.drawing_name, drawing_id),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, f"Drawing code '{data.drawing_code}' already exists in this project.") from None


def create_section(conn: Connection, project_id: str, data: SectionCreate) -> dict[str, Any]:
    with conn.transaction():
        _lock_project(conn, project_id)
        if data.after_section_id is None:
            position = _last_position(conn, project_id) + 1
        else:
            position = _normalize_sheet_order(conn, project_id, after_section_id=data.after_section_id)
        section = conn.execute(
            "INSERT INTO drawing_sections (project_id, name, sort_order) VALUES (%s, %s, %s)"
            " RETURNING section_id, name, sort_order",
            (project_id, data.name, position),
        ).fetchone()
        _refresh_sections(conn, project_id)
        return section


def update_section(conn: Connection, section_id: int, data: SectionUpdate) -> dict[str, Any]:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM drawing_sections WHERE section_id = %s", (section_id,)
        ).fetchone()
        if found is None:
            raise HTTPException(404, f"Section {section_id} was not found.")
        _lock_project(conn, found["project_id"])
        section = conn.execute(
            "UPDATE drawing_sections SET name = %s WHERE section_id = %s"
            " RETURNING section_id, name, sort_order",
            (data.name, section_id),
        ).fetchone()
        _refresh_sections(conn, found["project_id"])
        return section


def delete_section(conn: Connection, section_id: int) -> None:
    """Xoá dòng tiêu đề; bản vẽ bên dưới chuyển lên tiêu đề phía trên (hoặc không có nhóm)."""
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id FROM drawing_sections WHERE section_id = %s", (section_id,)
        ).fetchone()
        if found is None:
            raise HTTPException(404, f"Section {section_id} was not found.")
        _lock_project(conn, found["project_id"])
        conn.execute("DELETE FROM drawing_sections WHERE section_id = %s", (section_id,))
        _refresh_sections(conn, found["project_id"])


def delete_drawing(conn: Connection, drawing_id: int) -> None:
    with conn.transaction():
        found = conn.execute(
            "SELECT project_id, drawing_code FROM drawings WHERE drawing_id = %s", (drawing_id,)
        ).fetchone()
        if found is None:
            raise HTTPException(404, f"Drawing {drawing_id} was not found.")
        _lock_project(conn, found["project_id"])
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
    SELECT d.drawing_id, d.project_id, d.drawing_code, d.drawing_name, d.section, d.sort_order,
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
    query += " ORDER BY d.project_id, d.sort_order, d.drawing_id"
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
