"""Lưu một Planliste đã đọc (app.projects.planliste) thành dự án mới trong database, và xoá dự án.

File Excel gốc được giữ trong `data_dir` để làm mẫu xuất PDF. Database không lưu đường dẫn:
tên file suy ra từ Projekt ID, lấy bằng `template_file()`.
"""

import hashlib
import re
from pathlib import Path

import psycopg

from app.core.config import get_settings
from app.core.db import Connection
from app.projects.planliste import Planliste
from app.projects.service import project_not_found

TEMPLATE_DIR = "templates"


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


def save_project(conn: Connection, planliste: Planliste, content: bytes) -> None:
    """Ghi dự án, bản vẽ, lịch sử gửi và file gốc; commit một lần, lỗi thì không lưu gì."""
    file = template_file(planliste.project_id)
    # Ngoài khối try: trùng dự án thì không được đụng tới file của dự án đã có
    _insert_project(conn, planliste)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        _insert_drawings(conn, planliste)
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
        for table in ("submissions", "drawings", "projects"):
            conn.execute(f"DELETE FROM {table} WHERE project_id = %s", (project_id,))
    # Sau khi commit: xoá database lỗi thì dự án còn nguyên file mẫu
    template_file(project_id).unlink(missing_ok=True)


def _insert_project(conn: Connection, planliste: Planliste) -> None:
    try:
        conn.execute(
            "INSERT INTO projects (project_id, project_name, start_date, recipient) VALUES (%s, %s, %s, %s)",
            (planliste.project_id, planliste.project_name, planliste.start_date, planliste.recipient),
        )
    except psycopg.errors.UniqueViolation:
        raise ProjectExists(planliste.project_id) from None


def _insert_drawings(conn: Connection, planliste: Planliste) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO drawings (project_id, drawing_code, drawing_name, section) VALUES (%s, %s, %s, %s)",
            [(planliste.project_id, d.drawing_code, d.drawing_name, d.section) for d in planliste.drawings],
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
