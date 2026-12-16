"""Lưu một Planliste đã đọc (app.projects.planliste) thành dự án mới trong database, và xoá dự án.

File Excel gốc được giữ trong `data_dir` để làm mẫu xuất PDF. Database không lưu đường dẫn:
tên file suy ra từ Projekt ID, lấy bằng `template_file()`.
"""

import hashlib
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from app.core.config import get_settings
from app.core.db import Connection, connect
from app.projects.planliste import Planliste, PlanlisteError, read_planliste
from app.projects.service import project_not_found

TEMPLATE_DIR = "templates"
logger = logging.getLogger("uvicorn.error")


class ProjectExists(Exception):
    def __init__(self, project_id: str) -> None:
        super().__init__(f"Project {project_id} already exists and cannot be imported again.")


def template_file(project_id: str) -> Path:
    """File gốc của dự án: phần đọc được chỉ gồm ký tự an toàn, thêm mã băm để hai ID không trùng file.

    Luôn mang đuôi .xlsm, kể cả khi tải lên .xlsx: openpyxl và LibreOffice nhận dạng theo nội dung.
    """
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "_", project_id)[:80]
    digest = hashlib.sha256(project_id.encode()).hexdigest()[:8]
    return get_settings().data_dir / TEMPLATE_DIR / f"{safe_id}_{digest}.xlsm"


def check_new_project(conn: Connection, project_id: str) -> None:
    if conn.execute("SELECT 1 FROM projects WHERE project_id = %s", (project_id,)).fetchone():
        raise ProjectExists(project_id)


def backfill_project_created_at() -> None:
    """Gán `created_at` cho các dự án cũ từ thời điểm file Excel được lưu.

    Migration thêm cột `created_at` cho mọi dự án đã có cùng một mốc thời gian.
    File Excel gốc được ghi ngay khi nạp dự án, nên mtime của file phản ánh đúng
    thứ tự nạp ban đầu. Chỉ sửa các dòng còn mang mốc của migration; dự án nạp
    sau migration đã có `created_at` thật nên được giữ nguyên.
    """
    with connect() as conn:
        rows = conn.execute(
            "SELECT p.project_id FROM projects p"
            " JOIN schema_migrations m ON m.name = '015_project_created_at.sql'"
            " WHERE p.created_at = m.applied_at"
        ).fetchall()
        for row in rows:
            file = template_file(row["project_id"])
            if not file.is_file():
                continue
            created_at = datetime.fromtimestamp(file.stat().st_mtime, tz=timezone.utc)
            conn.execute(
                "UPDATE projects SET created_at = %s WHERE project_id = %s",
                (created_at, row["project_id"]),
            )


def backfill_drawing_sections() -> None:
    """Nạp dòng tiêu đề nhóm cho các dự án đã có, đọc lại từ file Excel mẫu.

    Dự án nạp sau migration 017 đã có tiêu đề ngay khi nạp. Dự án cũ được đánh dấu
    `sections_seeded = false`; lần khởi động đầu tiên nạp tiêu đề từ file mẫu rồi
    đánh dấu lại, nên sửa/xoá tiêu đề trong app không bị nạp lại lần sau.
    """
    with connect() as conn:
        projects = conn.execute(
            "SELECT project_id FROM projects WHERE NOT sections_seeded ORDER BY created_at, project_id"
        ).fetchall()
        for project in projects:
            project_id = project["project_id"]
            file = template_file(project_id)
            try:
                planliste = read_planliste(file.read_bytes())
            except (OSError, PlanlisteError) as exc:
                logger.warning("Cannot read the Planliste of %s for section titles: %s", project_id, exc)
                planliste = None
            if planliste is not None and planliste.sections:
                _seed_sections(conn, project_id, planliste)
            conn.execute(
                "UPDATE projects SET sections_seeded = true WHERE project_id = %s", (project_id,)
            )
            conn.commit()


def _seed_sections(conn: Connection, project_id: str, planliste: Planliste) -> None:
    """Thêm dòng tiêu đề và xếp lại bản vẽ theo đúng số dòng trong file.

    Bản vẽ thêm tay (không có trong file) được đẩy xuống cuối.
    """
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO drawing_sections (project_id, name, sort_order) VALUES (%s, %s, %s)",
            [(project_id, section.name, section.excel_row) for section in planliste.sections],
        )
        cursor.executemany(
            "UPDATE drawings SET section = %s, sort_order = %s"
            " WHERE project_id = %s AND drawing_code = %s",
            [
                (drawing.section, drawing.excel_row, project_id, drawing.drawing_code)
                for drawing in planliste.drawings
            ],
        )
    last_row = max(
        [drawing.excel_row for drawing in planliste.drawings]
        + [section.excel_row for section in planliste.sections]
    )
    conn.execute(
        """
        WITH extra AS (
            SELECT drawing_id, row_number() OVER (ORDER BY sort_order, drawing_id) AS position
            FROM drawings
            WHERE project_id = %s AND drawing_code <> ALL(%s)
        )
        UPDATE drawings d
        SET sort_order = %s + extra.position
        FROM extra
        WHERE d.drawing_id = extra.drawing_id
        """,
        (project_id, [drawing.drawing_code for drawing in planliste.drawings], last_row),
    )


def save_project(conn: Connection, planliste: Planliste, content: bytes) -> None:
    """Ghi dự án, bản vẽ, lịch sử gửi và file gốc; commit một lần, lỗi thì không lưu gì."""
    file = template_file(planliste.project_id)
    # Ngoài khối try: trùng dự án thì không được đụng tới file của dự án đã có
    _insert_project(conn, planliste)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        _insert_sheet(conn, planliste)
        _insert_sends(conn, planliste)
    except BaseException:
        # Xoá file trước: rollback cũng có thể lỗi khi mất kết nối
        file.unlink(missing_ok=True)
        conn.rollback()
        raise
    # Commit lỗi thì file được giữ lại: thừa một file còn hơn dự án mất file mẫu
    conn.commit()


def delete_project(conn: Connection, project_id: str) -> None:
    """Xoá dự án cùng bản vẽ, lịch sử gửi và file gốc; sau đó nạp lại file được như dự án mới."""
    with conn.transaction():
        # FOR UPDATE: chờ các lần tạo hay xoá lần gửi đang chạy của dự án này xong
        locked = conn.execute("SELECT 1 FROM projects WHERE project_id = %s FOR UPDATE", (project_id,))
        if locked.fetchone() is None:
            raise project_not_found(project_id)
        # submission_items xoá theo lần gửi (ON DELETE CASCADE)
        for table in ("submissions", "drawing_sections", "drawings", "projects"):
            conn.execute(f"DELETE FROM {table} WHERE project_id = %s", (project_id,))
    # Sau khi commit: xoá database lỗi thì dự án còn nguyên file mẫu
    template_file(project_id).unlink(missing_ok=True)


def _insert_project(conn: Connection, planliste: Planliste) -> None:
    try:
        conn.execute(
            "INSERT INTO projects (project_id, project_name, start_date, recipient, sections_seeded)"
            " VALUES (%s, %s, %s, %s, true)",
            (planliste.project_id, planliste.project_name, planliste.start_date, planliste.recipient),
        )
    except psycopg.errors.UniqueViolation:
        raise ProjectExists(planliste.project_id) from None


def _insert_sheet(conn: Connection, planliste: Planliste) -> None:
    """Bản vẽ và dòng tiêu đề dùng chung một dãy số thứ tự: sort_order = số dòng trong file."""
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO drawing_sections (project_id, name, sort_order) VALUES (%s, %s, %s)",
            [
                (planliste.project_id, section.name, section.excel_row)
                for section in planliste.sections
            ],
        )
        cursor.executemany(
            "INSERT INTO drawings (project_id, drawing_code, drawing_name, section, sort_order)"
            " VALUES (%s, %s, %s, %s, %s)",
            [
                (planliste.project_id, d.drawing_code, d.drawing_name, d.section, d.excel_row)
                for d in planliste.drawings
            ],
        )


def _insert_sends(conn: Connection, planliste: Planliste) -> None:
    project_id = planliste.project_id
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO submissions (project_id, versand_nr, submission_date, status, format,"
            " channel) VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (project_id, s.versand_nr, s.submission_date, s.status, s.format, s.channel)
                for s in planliste.sends
            ],
        )

        rows = cursor.execute("SELECT drawing_id, drawing_code FROM drawings WHERE project_id = %s", (project_id,))
        drawing_ids = {row["drawing_code"]: row["drawing_id"] for row in rows}
        # Lịch sử trong file chỉ tới bản vẽ theo số dòng
        codes = {d.excel_row: d.drawing_code for d in planliste.drawings}
        rows = cursor.execute("SELECT submission_id, versand_nr FROM submissions WHERE project_id = %s", (project_id,))
        submission_ids = {row["versand_nr"]: row["submission_id"] for row in rows}

        cursor.executemany(
            "INSERT INTO submission_items (submission_id, drawing_id, revision_index) VALUES (%s, %s, %s)",
            [
                (submission_ids[s.versand_nr], drawing_ids[codes[item.excel_row]], item.revision_index)
                for s in planliste.sends
                for item in s.items
            ],
        )
