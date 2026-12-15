"""Xuất PDF Planliste (task 07): các lần gửi 1..N của một dự án, điền vào file Excel gốc.

Module này lấy dữ liệu từ database và tính ô nào ghi gì; render_planliste.py mở file bằng
LibreOffice, ghi các ô đó và xuất PDF. Chỉ chạy được nơi có LibreOffice (image Docker).
"""

import json
import logging
import os
import shutil
import signal
import subprocess
import tempfile
from collections import defaultdict
from contextlib import suppress
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from fastapi import HTTPException
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from openpyxl.utils import column_index_from_string

from app.core.db import Connection
from app.projects import (
    FIRST_DRAWING_ROW,
    FIRST_SEND_COLUMN,
    LAST_SEND_COLUMN,
    SEND_CODES,
    SHEET_NAME,
    read_drawing_codes,
    template_file,
)
from app.submissions import submission_not_found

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
    submission = conn.execute(
        "SELECT project_id, versand_nr FROM submissions WHERE submission_id = %s", (submission_id,)
    ).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    project_id, last_nr = submission["project_id"], submission["versand_nr"]

    template = template_file(project_id)
    if not template.is_file():
        raise HTTPException(409, f"The original Excel file of project {project_id} was not found on the server.")

    drawings = conn.execute(
        "SELECT drawing_code FROM drawings WHERE project_id = %s ORDER BY drawing_id", (project_id,)
    ).fetchall()
    rows = _find_drawing_rows(template, [d["drawing_code"] for d in drawings])

    sends = conn.execute(
        "SELECT versand_nr, submission_date, status, format, channel FROM submissions"
        " WHERE project_id = %s AND versand_nr <= %s ORDER BY versand_nr",
        (project_id, last_nr),
    ).fetchall()
    items = conn.execute(
        "SELECT s.versand_nr, s.status, d.drawing_code, i.revision_index"
        " FROM submission_items i"
        " JOIN submissions s ON s.submission_id = i.submission_id"
        " JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE s.project_id = %s AND s.versand_nr <= %s ORDER BY s.versand_nr",
        (project_id, last_nr),
    ).fetchall()

    job = {
        "sheet": SHEET_NAME,
        "first_send_column": FIRST_SEND_COLUMN,
        "last_send_column": LAST_SEND_COLUMN,
        "first_drawing_row": FIRST_DRAWING_ROW,
        "send_count": last_nr,
        "cells": send_cells(sends, items, rows),
    }
    return f"{project_id}_Versand{last_nr:02d}.pdf", _render(template, job)


def export_submission_xlsx(conn: Connection, submission_id: int) -> tuple[str, bytes]:
    """Return the original project workbook with submission data through this submission filled in."""
    submission = conn.execute(
        "SELECT project_id, versand_nr FROM submissions WHERE submission_id = %s", (submission_id,)
    ).fetchone()
    if submission is None:
        raise submission_not_found(submission_id)
    project_id, last_nr = submission["project_id"], submission["versand_nr"]

    template = template_file(project_id)
    if not template.is_file():
        raise HTTPException(409, f"The original Excel file of project {project_id} was not found on the server.")

    drawings = conn.execute(
        "SELECT drawing_code FROM drawings WHERE project_id = %s ORDER BY drawing_id", (project_id,)
    ).fetchall()
    rows = _find_drawing_rows(template, [d["drawing_code"] for d in drawings])
    sends = conn.execute(
        "SELECT versand_nr, submission_date, status, format, channel FROM submissions"
        " WHERE project_id = %s AND versand_nr <= %s ORDER BY versand_nr",
        (project_id, last_nr),
    ).fetchall()
    items = conn.execute(
        "SELECT s.versand_nr, s.status, d.drawing_code, i.revision_index"
        " FROM submission_items i"
        " JOIN submissions s ON s.submission_id = i.submission_id"
        " JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE s.project_id = %s AND s.versand_nr <= %s ORDER BY s.versand_nr",
        (project_id, last_nr),
    ).fetchall()

    template_bytes = template.read_bytes()
    with ZipFile(BytesIO(template_bytes)) as archive:
        is_macro_enabled = "xl/vbaProject.bin" in archive.namelist()
    workbook = load_workbook(BytesIO(template_bytes), keep_vba=is_macro_enabled)
    sheet = workbook[SHEET_NAME]
    for row, column, value in send_cells(sends, items, rows):
        sheet.cell(row=row, column=column, value=value)
    output = BytesIO()
    workbook.save(output)
    extension = "xlsm" if is_macro_enabled else "xlsx"
    return f"{project_id}_Versand{last_nr:02d}.{extension}", output.getvalue()


def export_monthly_planliste_xlsx(
    conn: Connection, project_id: str, month_start: date
) -> tuple[str, bytes]:
    """Export the Planliste through month end and highlight drawings first sent in that month."""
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
    month_end = next_month - timedelta(days=1)
    first_sent = conn.execute(
        "SELECT DISTINCT ON (i.drawing_id) d.drawing_code, s.submission_date"
        " FROM submission_items i"
        " JOIN submissions s ON s.submission_id = i.submission_id"
        " JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE s.project_id = %s"
        " ORDER BY i.drawing_id, s.submission_date, s.versand_nr",
        (project_id,),
    ).fetchall()
    new_codes = [
        row["drawing_code"]
        for row in first_sent
        if month_start <= row["submission_date"] < next_month
    ]
    if not new_codes:
        raise HTTPException(409, "No drawings were first submitted in the selected month.")

    latest = conn.execute(
        "SELECT max(versand_nr) AS last_nr FROM submissions"
        " WHERE project_id = %s AND submission_date <= %s",
        (project_id, month_end),
    ).fetchone()
    last_nr = latest["last_nr"]
    if last_nr is None:
        raise HTTPException(409, "There are no submissions through the selected month.")

    template = template_file(project_id)
    if not template.is_file():
        raise HTTPException(409, f"The original Excel file of project {project_id} was not found on the server.")

    drawings = conn.execute(
        "SELECT drawing_code FROM drawings WHERE project_id = %s ORDER BY drawing_id", (project_id,)
    ).fetchall()
    rows = _find_drawing_rows(template, [drawing["drawing_code"] for drawing in drawings])
    sends = conn.execute(
        "SELECT versand_nr, submission_date, status, format, channel FROM submissions"
        " WHERE project_id = %s AND versand_nr <= %s ORDER BY versand_nr",
        (project_id, last_nr),
    ).fetchall()
    items = conn.execute(
        "SELECT s.versand_nr, s.status, d.drawing_code, i.revision_index"
        " FROM submission_items i"
        " JOIN submissions s ON s.submission_id = i.submission_id"
        " JOIN drawings d ON d.drawing_id = i.drawing_id"
        " WHERE s.project_id = %s AND s.versand_nr <= %s ORDER BY s.versand_nr",
        (project_id, last_nr),
    ).fetchall()

    template_bytes = template.read_bytes()
    with ZipFile(BytesIO(template_bytes)) as archive:
        is_macro_enabled = "xl/vbaProject.bin" in archive.namelist()
    workbook = load_workbook(BytesIO(template_bytes), keep_vba=is_macro_enabled)
    sheet = workbook[SHEET_NAME]
    for row, column, value in send_cells(sends, items, rows):
        sheet.cell(row=row, column=column, value=value)

    yellow = PatternFill(fill_type="solid", fgColor="FFFF00")
    for code in new_codes:
        row = rows[code]
        # Highlight Dokument Bezeichnung, the adjacent column, and Dokument Nr.
        for column in (1, 2, 3):
            sheet.cell(row=row, column=column).fill = yellow

    output = BytesIO()
    workbook.save(output)
    extension = "xlsm" if is_macro_enabled else "xlsx"
    return f"{project_id}_Planliste_{month_start:%Y-%m}.{extension}", output.getvalue()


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


def _find_drawing_rows(template: Path, codes: list[str]) -> dict[str, int]:
    """Số dòng của từng mã bản vẽ, tìm ở cột C của file gốc; 409 nếu mã thiếu hoặc nằm ở nhiều dòng."""
    rows_by_code: defaultdict[str, list[int]] = defaultdict(list)
    for row, code in read_drawing_codes(template.read_bytes()).items():
        rows_by_code[code].append(row)

    missing = [code for code in codes if code not in rows_by_code]
    if missing:
        raise HTTPException(
            409,
            f"Drawing codes not found in column C of the original Excel file: {len(missing)}. "
            f"For example, {missing[0]}.",
        )
    for code in codes:
        if len(rows_by_code[code]) > 1:
            listed = ", ".join(map(str, rows_by_code[code]))
            raise HTTPException(
                409,
                f"Drawing code {code} appears more than once in column C of the original Excel file, "
                f"on rows {listed}.",
            )
    return {code: rows_by_code[code][0] for code in codes}


def _render(template: Path, job: dict[str, Any]) -> bytes:
    """Xuất trên bản sao trong thư mục tạm; thư mục bị xoá khi xong, kể cả khi lỗi."""
    with tempfile.TemporaryDirectory(prefix="planliste-") as directory:
        work = Path(directory)
        source = work / f"source{template.suffix}"
        shutil.copyfile(template, source)
        output = work / "planliste.pdf"
        job_file = work / "job.json"
        job_file.write_text(json.dumps(job | {"source": str(source), "output": str(output)}), encoding="utf-8")
        _run_render_script(job_file)
        return output.read_bytes()


def _run_render_script(job_file: Path) -> None:
    # Môi trường tối thiểu: LibreOffice mở file do người dùng tải lên, không được thấy DATABASE_URL.
    # HOME và TMPDIR trỏ vào thư mục tạm để mọi file LibreOffice sinh ra đều bị xoá.
    work = str(job_file.parent)
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": work, "TMPDIR": work}
    with subprocess.Popen(
        [SYSTEM_PYTHON, "-I", str(RENDER_SCRIPT), str(job_file)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        start_new_session=True,  # script và soffice chung một nhóm tiến trình, để tắt cả hai
    ) as process:
        try:
            _, stderr = process.communicate(timeout=RENDER_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            logger.error("PDF export took more than %s seconds", RENDER_TIMEOUT_SECONDS)
            raise HTTPException(504, "PDF export timed out. Please try again.") from None
        finally:
            # Dọn soffice còn sót khi script lỗi hoặc quá giờ
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
    if process.returncode != 0:
        logger.error("PDF export failed (code %s): %s", process.returncode, stderr.decode(errors="replace")[-4000:])
        raise HTTPException(500, "Could not create the PDF from the project's Excel file.")
