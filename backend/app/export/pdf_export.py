"""Build all Planliste exports from the original workbook and current project records."""

import json
import logging
import os
import signal
import subprocess
import tempfile
from contextlib import suppress
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from openpyxl.utils import column_index_from_string

from app.core.db import Connection
from app.projects import (
    FIRST_SEND_COLUMN,
    SEND_CODES,
    SHEET_NAME,
)
from app.projects.template_sources import attach_sources, load_original
from app.projects.planliste import submission_key
from app.submissions import submission_not_found

from .planliste_workbook import build_workbook

logger = logging.getLogger("uvicorn.error")

# Python hệ thống của Debian: chỉ bản này có module `uno`
SYSTEM_PYTHON = "/usr/bin/python3"
RENDER_SCRIPT = Path(__file__).with_name("render_planliste.py")
RENDER_TIMEOUT_SECONDS = 60

# Cột E (Aktueller Status); "-" là quy ước của file cho bản vẽ chưa gửi
STATUS_COLUMN = column_index_from_string("E")
NOT_SENT = "-"

Cell = tuple[int, int, int | str]  # dòng, cột (tính từ 1), giá trị


def export_submission_pdf(conn: Connection, submission_id: int) -> tuple[str, bytes]:
    """Trả về tên file và nội dung PDF gồm các lần gửi từ 1 tới lần gửi này."""
    filename, workbook = export_submission_xlsx(conn, submission_id)
    return f"{Path(filename).stem}.pdf", _render(workbook, Path(filename).suffix)


def export_submission_xlsx(conn: Connection, submission_id: int) -> tuple[str, bytes]:
    """Return the original project workbook with submission data through this submission filled in."""
    submission = conn.execute(
        "SELECT project_id, versand_nr FROM submissions WHERE submission_id = %s", (submission_id,)
    ).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    project_id, last_nr = submission["project_id"], submission["versand_nr"]

    ext, payload, _ = _excel(conn, project_id, last_nr)
    return f"{project_id}_Planliste_{last_nr:03d}.{ext}", payload


def _month_first_sent_codes(conn: Connection, project_id: str, month_start: date) -> list[str]:
    next_month = (
        date(month_start.year + 1, 1, 1)
        if month_start.month == 12
        else date(month_start.year, month_start.month + 1, 1)
    )
    first_sent = conn.execute(
        "SELECT DISTINCT ON (i.drawing_id) d.drawing_code, s.submission_date"
        " FROM submission_items i"
        " JOIN submissions s ON s.submission_id = i.submission_id"
        " JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE s.project_id = %s"
        " ORDER BY i.drawing_id, s.submission_date, s.versand_nr",
        (project_id,),
    ).fetchall()
    return [
        row["drawing_code"]
        for row in first_sent
        if month_start <= row["submission_date"] < next_month
    ]


def monthly_planliste_available(conn: Connection, project_id: str, month_start: date) -> bool:
    """Whether any drawing has its first submission in the selected month."""
    project = conn.execute(
        "SELECT 1 FROM projects WHERE project_id = %s", (project_id,)
    ).fetchone()
    if project is None:
        raise HTTPException(404, f"Project {project_id} was not found.")
    return bool(_month_first_sent_codes(conn, project_id, month_start))


def export_monthly_planliste_xlsx(
    conn: Connection, project_id: str, month_start: date
) -> tuple[str, bytes]:
    """Export through the month's last submission and highlight drawings first sent that month."""
    project = conn.execute(
        "SELECT 1 FROM projects WHERE project_id = %s", (project_id,)
    ).fetchone()
    if project is None:
        raise HTTPException(404, f"Project {project_id} was not found.")

    next_month = (
        date(month_start.year + 1, 1, 1)
        if month_start.month == 12
        else date(month_start.year, month_start.month + 1, 1)
    )
    new_codes = _month_first_sent_codes(conn, project_id, month_start)
    if not new_codes:
        raise HTTPException(409, "No drawings were first submitted in the selected month.")

    latest = conn.execute(
        "SELECT versand_nr AS last_nr FROM submissions"
        " WHERE project_id = %s AND submission_date >= %s AND submission_date < %s"
        " ORDER BY submission_date DESC, versand_nr DESC LIMIT 1",
        (project_id, month_start, next_month),
    ).fetchone()
    last_nr = latest["last_nr"]
    if last_nr is None:
        raise HTTPException(409, "There are no submissions in the selected month.")

    ext, payload, _ = _excel(conn, project_id, last_nr, set(new_codes))
    return f"{project_id}_Planliste_{month_start:%Y-%m}.{ext}", payload


def export_project_planliste_xlsx(conn: Connection, project_id: str, *, edit: bool = False) -> tuple[str, bytes]:
    """Xuất lại file Planliste theo đúng mẫu Excel đã nạp, với nội dung hiện tại của sheet.

    Giữ định dạng, công thức và macro của file mẫu; phần dòng tiêu đề nhóm và bản vẽ
    được dựng lại theo đúng thứ tự, tên và mã đang có trong app.
    """
    project = conn.execute(
        "SELECT 1 FROM projects WHERE project_id = %s", (project_id,)
    ).fetchone()
    if project is None:
        raise HTTPException(404, f"Project {project_id} was not found.")

    ext, payload, latest_nr = _excel(conn, project_id, edit=edit)
    suffix = f"_{latest_nr:03d}" if latest_nr is not None else ""
    if edit:
        suffix = "_Edit"
    return f"{project_id}_Planliste{suffix}.{ext}", payload


def _excel(
    conn: Connection,
    project_id: str,
    last_nr: int | None = None,
    yellow_codes: set[str] | None = None,
    edit: bool = False,
) -> tuple[str, bytes, int | None]:
    template, sources = load_original(conn, project_id)
    sections = conn.execute(
        "SELECT section_id, name, sort_order FROM drawing_sections"
        " WHERE project_id = %s ORDER BY sort_order, section_id",
        (project_id,),
    ).fetchall()
    drawings = conn.execute(
        "SELECT drawing_id, drawing_code, drawing_name, sort_order FROM drawings"
        " WHERE project_id = %s ORDER BY sort_order, drawing_id",
        (project_id,),
    ).fetchall()
    attach_sources(sources, sections, drawings)
    params = {"project": project_id, "nr": last_nr}
    sends = conn.execute(
        "SELECT submission_id, versand_nr, submission_date, status, format, channel FROM submissions"
        " WHERE project_id = %(project)s AND (%(nr)s::integer IS NULL OR versand_nr <= %(nr)s)"
        " ORDER BY versand_nr",
        params,
    ).fetchall()
    items = conn.execute(
        "SELECT s.versand_nr, s.status, d.drawing_code, i.revision_index"
        " FROM submission_items i"
        " JOIN submissions s ON s.submission_id = i.submission_id"
        " JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE s.project_id = %(project)s AND (%(nr)s::integer IS NULL OR s.versand_nr <= %(nr)s)"
        " ORDER BY s.versand_nr, d.drawing_id",
        params,
    ).fetchall()
    source = None
    # Print Planliste and individual submissions highlight the last included send.
    # Monthly and editing exports retain their own template formatting.
    numbered_export = yellow_codes is None and not edit
    red_send_nr = None
    if numbered_export and sends:
        last = sends[-1]
        red_send_nr = last["versand_nr"]
        source = submission_key(project_id, last["submission_id"], last["versand_nr"], last["submission_date"])
    ext, payload = build_workbook(
        template, sections, drawings, sends, items, send_cells,
        yellow_codes or set(), red_send_nr, edit=edit or numbered_export, source_key=source,
    )
    return ext, payload, sends[-1]["versand_nr"] if sends else None


def send_cells(
    sends: list[dict[str, Any]], items: list[dict[str, Any]], drawing_rows: dict[str, int]
) -> list[Cell]:
    """Các ô cần ghi. Lần gửi k nằm ở cột thứ k kể từ cột G; `items` xếp theo Versand Nr tăng dần.
    `drawing_rows` là số dòng của từng mã bản vẽ trong file gốc.
    """
    cells: list[Cell] = []
    for send in sends:
        column = FIRST_SEND_COLUMN + send["versand_nr"] - 1
        day = send["submission_date"]
        # Dòng 6-9: Versand Nr, ngày, tháng, năm 2 số; dòng 15-17 theo SEND_CODES
        values = {6: send["versand_nr"], 7: day.day, 8: day.month, 9: day.year % 100}
        values |= {row: send[field] for field, row, *_ in SEND_CODES}
        cells += [(row, column, value) for row, value in values.items()]

    # Cột E: status của lần gửi mới nhất (tính tới lần đang in) có chứa bản vẽ
    current_status: dict[int, str] = {}
    for item in items:
        column = FIRST_SEND_COLUMN + item["versand_nr"] - 1
        # Index 0 ghi dạng số như trong file, chữ a, b, c... ghi dạng chữ
        index = item["revision_index"]
        row = drawing_rows[item["drawing_code"]]
        value: int | str = int(index) if index.isdigit() else index
        cells.append((row, column, value))
        current_status[row] = item["status"]
    cells += [(row, STATUS_COLUMN, current_status.get(row, NOT_SENT)) for row in drawing_rows.values()]
    return cells


def _render(workbook: bytes, suffix: str) -> bytes:
    """Print the very same workbook that the submission's Excel button returns."""
    with tempfile.TemporaryDirectory(prefix="planliste-") as directory:
        work = Path(directory)
        source = work / f"source{suffix}"
        source.write_bytes(workbook)
        output = work / "planliste.pdf"
        job_file = work / "job.json"
        job_file.write_text(json.dumps({
            "sheet": SHEET_NAME, "source": str(source), "output": str(output),
        }), encoding="utf-8")
        run_render_script(job_file)
        return output.read_bytes()


def run_render_script(job_file: Path, script: Path = RENDER_SCRIPT) -> None:
    # Môi trường tối thiểu: LibreOffice mở file do người dùng tải lên, không được thấy DATABASE_URL.
    # HOME và TMPDIR trỏ vào thư mục tạm để mọi file LibreOffice sinh ra đều bị xoá.
    work = str(job_file.parent)
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": work, "TMPDIR": work}
    with subprocess.Popen(
        [SYSTEM_PYTHON, "-I", str(script), str(job_file)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        start_new_session=True,  # script và soffice chung một nhóm tiến trình, để tắt cả hai
    ) as process:
        try:
            _, stderr = process.communicate(timeout=RENDER_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            logger.error("File export took more than %s seconds", RENDER_TIMEOUT_SECONDS)
            raise HTTPException(504, "File export timed out. Please try again.") from None
        finally:
            # Dọn soffice còn sót khi script lỗi hoặc quá giờ
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
    if process.returncode != 0:
        logger.error("File export failed (code %s): %s", process.returncode, stderr.decode(errors="replace")[-4000:])
        if script != RENDER_SCRIPT:
            raise HTTPException(500, "Could not generate the bill from the hours file.")
        raise HTTPException(500, "Could not create the PDF from the project's Excel file.")
