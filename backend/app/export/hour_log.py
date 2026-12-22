"""Recognize the seven-column team log and capture the bill's NT at upload time."""

import re
import unicodedata
from io import BytesIO

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell

from app.export.bills import MAX_BILL_ROWS, REQUIRED, _text, _work_date, _work_hours, charge_key


COLUMNS = ("NT", "người sửa", "plancode", "ngày sửa", "số giờ", "nội dung", "Submission")


def _label(value):
    value = unicodedata.normalize("NFD", _text(value).casefold())
    return "".join(c for c in value if c.isalnum())


def _find_header(book):
    keys = [_label(c) for c in COLUMNS]
    found = None
    for sheet in book.worksheets:
        if sheet.sheet_state != "visible":
            continue
        for number, row in enumerate(sheet.iter_rows(values_only=True), 1):
            header = [_label(value) for value in row]
            if not all(key in header for key in keys):
                continue
            if any(header.count(key) != 1 for key in keys):
                raise HTTPException(422, f"Duplicate hours columns in {sheet.title}, row {number}.")
            if found is not None:
                raise HTTPException(422, "Multiple hours tables found. Upload one project sheet at a time.")
            found = sheet, number, [header.index(key) for key in keys]
            break
    if found is None:
        raise HTTPException(422, "Expected hours columns: " + ", ".join(COLUMNS) + ".")
    return found


def _snapshot(project, charge, target, records):
    # Internal workbook only. Keep the selected number stable if Timeline renumbers a submission.
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Project Detail")
    sheet.append(["project", "user_name", "task", "date", "hour", "description",
                  "log_nt", "log_target", "log_submission"])
    for user, code, day, hours, description, nr in records:
        cells = []
        for value in (project, user, code, day, str(hours), description, charge, target, nr):
            cell = WriteOnlyCell(sheet, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            cells.append(cell)
        sheet.append(cells)
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def prepare_hours(content: bytes, submission) -> bytes | None:
    """Return a snapshot for a shared log, or None for an existing Project Detail export."""
    book = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
    try:
        legacy = book["Project Detail"] if "Project Detail" in book else book.active
        if legacy is not None and hasattr(legacy, "iter_rows"):
            first = next(legacy.iter_rows(max_row=1, values_only=True), ())
            if REQUIRED.issubset({_text(cell).lower() for cell in first}):
                return None

        sheet, header, indices = _find_header(book)
        charge = charge_key(submission["extra_charge_id"])
        target = submission["versand_nr"]
        if not charge:
            raise HTTPException(422, "Set ID Extra charges on this submission before importing the hours log.")
        records = []
        for number, values in enumerate(sheet.iter_rows(min_row=header + 1, values_only=True), header + 1):
            raw = [values[i] if i < len(values) else None for i in indices]
            if not any(_text(value) for value in raw):
                continue
            nt, user, code, day, hours, description, nr = raw
            if not charge_key(nt):
                raise HTTPException(422, f"Missing NT on row {number}.")
            if charge_key(nt) != charge:
                continue
            match = re.fullmatch(r"#?\s*([0-9]{1,10})(?:\.0+)?", _text(nr))
            if not match or int(match[1]) == 0:
                raise HTTPException(422, f"Invalid Submission on row {number}.")
            if not _text(user) or not _text(code):
                raise HTTPException(422, f"Missing người sửa or plancode on row {number}.")
            if len(records) >= MAX_BILL_ROWS:
                raise HTTPException(422, "Too many entries for one NT.")
            records.append((_text(user), _text(code), _work_date(day, number),
                            _work_hours(hours, number), _text(description), int(match[1])))
        if not any(record[-1] == target for record in records):
            raise HTTPException(422, f"No hours match {submission['extra_charge_id']} and Submission #{target}.")
        return _snapshot(submission["project_id"], charge, target, records)
    finally:
        book.close()
