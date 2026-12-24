"""Đọc file Excel Planliste (sheet DOCUMENTLIST). Không dùng API hay database.

Bố cục sheet xem trong docs/tasks/README.md, quy tắc đọc trong docs/tasks/03-nap-file-excel.md.

    planliste = read_planliste(Path("file.xlsm").read_bytes())

File không đọc được hoặc có dữ liệu sai thì ném PlanlisteError, liệt kê các lỗi tìm thấy.
"""

import re
from hashlib import sha256
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.worksheet._reader import WorkSheetParser
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

SHEET_NAME = "DOCUMENTLIST"
EDIT_MARKER = "__PM_DRAWING_ID_V1__"


def fingerprint(value) -> str:
    """Compare exported values without duplicating drawing titles in hidden cells."""
    return sha256(str(value or "").encode()).hexdigest()[:32]


def submission_key(project_id, submission_id, nr, day):
    return fingerprint((project_id, submission_id, nr, str(day)))

# Dòng tiêu đề nhóm đầu tiên nằm trên dòng bản vẽ đầu tiên (dòng 25: BEWEHRUNGSPLÄNE)
FIRST_SECTION_ROW = 25
FIRST_DRAWING_ROW = 32
# Cột gửi G -> AU
FIRST_SEND_COLUMN = column_index_from_string("G")
LAST_SEND_COLUMN = column_index_from_string("AU")

REVISION_PATTERN = re.compile(r"0|[1-9]\d*|[a-z]+")

# Mã ở dòng 15 / 16 / 17 và giá trị mặc định nếu ô bị để trống trong file
SEND_CODES = (
    ("status", 15, "Status", ("V", "P", "F")),
    ("format", 16, "Format", ("H", "S")),
    ("channel", 17, "Ausgabe", ("P", "M", "W")),
)
SEND_DEFAULTS = {"status": "V", "format": "S", "channel": "M"}

MAX_ERRORS_SHOWN = 20


class PlanlisteError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        shown = errors[:MAX_ERRORS_SHOWN]
        if len(errors) > len(shown):
            shown.append(f"... and {len(errors) - len(shown)} more errors.")
        super().__init__("\n".join(shown))


@dataclass(frozen=True)
class _CellValue:
    value: object = None
    number_format: str = "General"


class _ParsedSheet:
    """Small sparse cell map so large formatted workbooks don't inflate RAM in openpyxl."""

    def __init__(self, cells: dict[tuple[int, int], _CellValue], max_row: int, max_column: int):
        self._cells = cells
        self.max_row = max_row
        self.max_column = max_column
        self.hidden_rows: set[int] = set()

    def __getitem__(self, reference: str) -> _CellValue:
        from openpyxl.utils.cell import coordinate_to_tuple

        row, column = coordinate_to_tuple(reference)
        return self.cell(row, column)

    def cell(self, row: int, column: int) -> _CellValue:
        return self._cells.get((row, column), _CellValue())


@dataclass(frozen=True)
class Drawing:
    excel_row: int
    drawing_code: str
    drawing_name: str | None
    section: str | None


@dataclass(frozen=True)
class Section:
    """Dòng tiêu đề nhóm trong sheet: cột A có chữ, cột C trống.

    Hiển thị thành một dòng riêng trong bảng trên web, sửa được như sửa một ô Excel.
    """

    excel_row: int
    name: str


@dataclass(frozen=True)
class Item:
    excel_row: int
    revision_index: str


@dataclass(frozen=True)
class Send:
    versand_nr: int
    submission_date: date
    status: str
    format: str
    channel: str
    items: list[Item]


@dataclass(frozen=True)
class SkippedRow:
    excel_row: int
    text: str


@dataclass(frozen=True)
class Planliste:
    project_id: str
    project_name: str | None
    start_date: date | None
    recipient: str | None
    drawings: list[Drawing]
    # Các dòng tiêu đề nhóm, theo thứ tự trong file, xen giữa các bản vẽ
    sections: list[Section]
    sends: list[Send]
    skipped_rows: list[SkippedRow]
    warnings: list[str]
    hidden_only_titles: frozenset[str] = frozenset()


def read_planliste(content: bytes) -> Planliste:
    sheet, formula_rows = _open(content)
    errors: list[str] = []
    warnings: list[str] = []

    project_id = _text(sheet["B2"])
    if project_id is None:
        errors.append("Cell B2 (Projekt ID) is empty.")
    elif "/" in project_id:  # Projekt ID nằm trong đường dẫn API /projects/{id}/...
        errors.append(f"Cell B2 (Projekt ID) must not contain '/', found {project_id!r}.")

    start_date = _date(sheet["B4"].value)
    if start_date is None and _text(sheet["B4"]) is not None:
        warnings.append(f"Cell B4 (start date) is not a date ({sheet['B4'].value!r}): left empty.")

    drawings, sections, skipped_rows, hidden_titles = _read_sheet(sheet, formula_rows)
    _check_unique_codes(drawings, errors)
    sends = _read_sends(sheet, drawings, errors, warnings)
    _warn_ignored_cells(sheet, drawings, [*sections, *skipped_rows], warnings)

    if errors:
        raise PlanlisteError(errors)
    return Planliste(
        project_id=project_id,
        project_name=_text(sheet["B3"]),
        start_date=start_date,
        recipient=_text(sheet["A12"]),
        drawings=drawings,
        sections=sections,
        sends=sends,
        skipped_rows=skipped_rows,
        warnings=warnings,
        hidden_only_titles=frozenset(hidden_titles.difference(s.name for s in sections)),
    )


@dataclass
class DrawingUpdateFile:
    drawings: list[Drawing]
    sections: list[Section]
    keys: dict[int, str]
    baseline: dict[int, list[str]]
    number: int | None
    source: str | None
    order: str | None
    history: dict[int, tuple]


def read_drawing_update(content: bytes, project_id: str) -> DrawingUpdateFile:
    """Read the register. Submission columns are evidence for matching, never imported."""
    sheet, formulas = _open(content)
    if _text(sheet["B2"]) != project_id:
        raise PlanlisteError([f"Select the Planliste for {project_id}. Check project ID in B2."])
    drawings, sections, _, _ = _read_sheet(sheet, formulas)
    errors = []
    _check_unique_codes(drawings, errors)
    if not drawings:
        errors.append("No drawings found. Check the codes in column C of DOCUMENTLIST.")
    if errors:
        raise PlanlisteError(errors)
    # A submitted workbook may itself have been used as the original template.
    column = next((c for c in range(sheet.max_column, 0, -1)
                   if sheet.cell(6, c).value == EDIT_MARKER), None)
    keys, baseline = {}, {}
    source = order = None
    columns = {c: _integer(sheet.cell(6, c).value)
               for c in range(FIRST_SEND_COLUMN, _last_send_column(sheet) + 1)}
    number = max((n for n in columns.values() if n), default=None)
    if column:
        stamp = _text(sheet.cell(7, column)) or ""
        if stamp.startswith("PM2:"):
            fields = stamp.split(":")
            if len(fields) != 4 or fields[1] != str(number):
                raise PlanlisteError(["The submission headers changed. Use the original Versand numbers."])
            source, order = fields[2:]
        for row in range(FIRST_DRAWING_ROW, sheet.max_row + 1):
            key = _text(sheet.cell(row, column))
            if key and key.startswith("d:") and (row in formulas or not _text(sheet.cell(row, 3))):
                raise PlanlisteError([f"Enter a drawing code in C{row} or remove the entire row."])
        for item in [*drawings, *sections]:
            value = _text(sheet.cell(item.excel_row, column))
            if value:
                key, *fields = value.split("|")
                keys[item.excel_row] = key
                if source and fields:
                    baseline[item.excel_row] = fields
    history = {}
    for d in drawings:
        history[d.excel_row] = tuple(sorted(
            (nr, index) for c, nr in columns.items()
            if nr and (index := _revision_index(sheet.cell(d.excel_row, c))) is not None
        ))
    return DrawingUpdateFile(drawings, sections, keys, baseline, number, source, order, history)


def read_drawing_codes(content: bytes) -> dict[int, str]:
    """Mã bản vẽ (cột C) theo số dòng, đọc giống hệt lúc nạp file."""
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    try:
        rows = workbook[SHEET_NAME].iter_rows(min_row=FIRST_DRAWING_ROW, min_col=3, max_col=3)
        codes = {number: _displayed_text(cell) for number, (cell,) in enumerate(rows, start=FIRST_DRAWING_ROW)}
    finally:
        workbook.close()
    return {number: code for number, code in codes.items() if code is not None}


def _open(content: bytes) -> tuple[_ParsedSheet, set[int]]:
    """Stream the workbook twice; never expand its formatted blank cells into a full workbook."""
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl ném nhiều loại lỗi khác nhau với file hỏng
        raise PlanlisteError(
            ["Could not read the file. Choose an Excel Planliste file (.xlsm or .xlsx)."]
        ) from exc
    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise PlanlisteError([f'The file has no sheet "{SHEET_NAME}".'])
        worksheet = workbook[SHEET_NAME]
        # Some Planliste workbooks format thousands of unused columns. Only scan
        # through the last column that has a submission number on row 6 (and at
        # least the standard G:AU range), otherwise read_only still iterates all
        # formatted blank cells and can take minutes on the hosted service.
        header_values = next(
            worksheet.iter_rows(
                min_row=6,
                max_row=6,
                min_col=1,
                max_col=worksheet.max_column,
                values_only=True,
            ),
            (),
        )
        relevant_max_column = max(
            LAST_SEND_COLUMN,
            max((column for column, value in enumerate(header_values, start=1) if value is not None), default=0),
        )
        cached_cells: dict[tuple[int, int], _CellValue] = {}
        for row in worksheet.iter_rows(max_col=relevant_max_column):
            for cell in row:
                if cell.value is not None:
                    cached_cells[(cell.row, cell.column)] = _CellValue(cell.value, cell.number_format)
        # ReadOnlyWorksheet discards row dimensions. Collect them during the
        # formula pass without loading a second workbook or scanning a third time.
        with worksheet._get_source() as stream:
            parser = WorkSheetParser(stream, worksheet._shared_strings, data_only=False)
            formula_rows = {
                row for row, cells in parser.parse()
                for cell in cells if cell["column"] == 3
                and isinstance(cell["value"], str) and cell["value"].startswith("=")
            }
    finally:
        workbook.close()
    last_row = worksheet.max_row or max((r for r, _ in cached_cells), default=0)
    sheet = _ParsedSheet(cached_cells, last_row, relevant_max_column)
    sheet.hidden_rows = {int(row) for row, attrs in parser.row_dimensions.items()
                         if attrs.get("hidden") in ("1", "true")}
    return sheet, formula_rows


def _read_sheet(
    sheet: _ParsedSheet, formula_rows: set[int]
) -> tuple[list[Drawing], list[Section], list[SkippedRow], set[str]]:
    hidden_titles: set[str] = set()
    drawings: list[Drawing] = []
    sections: list[Section] = []
    skipped: list[SkippedRow] = []
    section: str | None = None

    for row in range(FIRST_SECTION_ROW, sheet.max_row + 1):
        name = _text(sheet[f"A{row}"])
        if row in formula_rows:  # dòng đếm bản vẽ; dòng có tên thì báo là bị bỏ qua
            if name is not None:
                skipped.append(SkippedRow(row, name))
            continue
        code = _displayed_text(sheet[f"C{row}"])

        if code is None:
            # Dòng có chữ ở A, không có mã: dòng tiêu đề nhóm. Dòng ẩn trong Excel thì bỏ qua.
            if name is None:
                continue
            if row in sheet.hidden_rows:
                hidden_titles.add(name)
                continue
            # Tiêu đề lặp lại liền nhau (cùng tên) chỉ giữ một dòng
            if not sections or sections[-1].name != name:
                sections.append(Section(excel_row=row, name=name))
            section = name
            continue

        if row < FIRST_DRAWING_ROW:
            skipped.append(SkippedRow(row, name or code))
            continue

        drawings.append(Drawing(excel_row=row, drawing_code=code, drawing_name=name, section=section))
    return drawings, sections, skipped, hidden_titles


def _check_unique_codes(drawings: list[Drawing], errors: list[str]) -> None:
    rows_by_code: defaultdict[str, list[int]] = defaultdict(list)
    for drawing in drawings:
        rows_by_code[drawing.drawing_code].append(drawing.excel_row)
    for code, rows in rows_by_code.items():
        if len(rows) > 1:
            errors.append(f"Drawing code {code} appears more than once, on rows {', '.join(map(str, rows))}.")


def _last_send_column(sheet: Worksheet) -> int:
    """Only accept consecutive extra send headers, never arbitrary company notes."""
    last = LAST_SEND_COLUMN
    while last < sheet.max_column:
        column = last + 1
        if _integer(sheet.cell(6, column).value) != column - FIRST_SEND_COLUMN + 1:
            break
        if not _send_date(sheet, column):
            break
        last = column
    return last


def _read_sends(
    sheet: Worksheet, drawings: list[Drawing], errors: list[str], warnings: list[str]
) -> list[Send]:
    """Mỗi cột gửi có giá trị ở dòng 6 là một lần gửi, kể cả khi không có bản vẽ nào."""
    sends: list[Send] = []
    column_by_nr: dict[int, str] = {}
    defaulted_columns: defaultdict[tuple[str, int, str], list[str]] = defaultdict(list)

    for column in range(FIRST_SEND_COLUMN, _last_send_column(sheet) + 1):
        letter = get_column_letter(column)
        nr_cell = sheet.cell(6, column)
        if _text(nr_cell) is None:
            continue
        error_count = len(errors)

        versand_nr = _integer(nr_cell.value)
        if versand_nr is None or versand_nr < 1:
            errors.append(f"Cell {letter}6: Versand Nr must be a positive whole number, found {nr_cell.value!r}.")
        elif versand_nr in column_by_nr:
            errors.append(f"Versand Nr {versand_nr} appears in both column {column_by_nr[versand_nr]} and column {letter}.")
        else:
            column_by_nr[versand_nr] = letter

        submission_date = _send_date(sheet, column)
        if submission_date is None:
            values = ", ".join(repr(sheet.cell(row, column).value) for row in (7, 8, 9))
            errors.append(
                f"Column {letter}: invalid submission date in rows 7-9 (Tag, Monat, 2-digit Jahr): {values}."
            )

        codes: dict[str, str] = {}
        for field, row, label, allowed in SEND_CODES:
            value = _text(sheet.cell(row, column))
            if value is None:
                codes[field] = SEND_DEFAULTS[field]
                defaulted_columns[(field, row, label)].append(letter)
            elif value in allowed:
                codes[field] = value
            else:
                errors.append(f"Cell {letter}{row} ({label}) must be {'/'.join(allowed)}, found {value!r}.")

        items: list[Item] = []
        for drawing in drawings:
            revision_index = _revision_index(sheet.cell(drawing.excel_row, column))
            if revision_index is None:
                continue
            if REVISION_PATTERN.fullmatch(revision_index):
                items.append(Item(drawing.excel_row, revision_index))
            else:
                errors.append(
                    f"Cell {letter}{drawing.excel_row}: index must be 0 or a lowercase letter (a, b, c...), "
                    f"found {revision_index!r}."
                )

        if len(errors) == error_count:
            sends.append(Send(versand_nr, submission_date, items=items, **codes))

    for (field, row, label), cols in defaulted_columns.items():
        listed = ", ".join(cols[:10])
        more = f" and {len(cols) - 10} more" if len(cols) > 10 else ""
        warnings.append(
            f"Empty {label} (row {row}) in column(s) {listed}{more}: defaulted to {SEND_DEFAULTS[field]!r}."
        )

    return sorted(sends, key=lambda send: send.versand_nr)


def _warn_ignored_cells(
    sheet: Worksheet,
    drawings: list[Drawing],
    other_rows: list[Section | SkippedRow],
    warnings: list[str],
) -> None:
    """Báo các ô index sẽ không được nạp, để không mất lịch sử mà người dùng không biết."""
    drawing_rows = [drawing.excel_row for drawing in drawings]
    skipped_numbers = {row.excel_row for row in other_rows}
    for column in range(FIRST_SEND_COLUMN, _last_send_column(sheet) + 1):
        has_nr = _text(sheet.cell(6, column)) is not None
        rows = skipped_numbers if has_nr else [*drawing_rows, *skipped_numbers]
        ignored = sorted(row for row in rows if _text(sheet.cell(row, column)) is not None)
        if ignored:
            reason = "the row has no drawing code" if has_nr else "the column has no Versand Nr in row 6"
            cells = ", ".join(f"{get_column_letter(column)}{row}" for row in ignored[:10])
            more = f" and {len(ignored) - 10} more cells" if len(ignored) > 10 else ""
            warnings.append(f"Cells not imported, {cells}{more}: {reason}.")


def _text(cell) -> str | None:
    """Giá trị ô dưới dạng chữ, bỏ khoảng trắng hai đầu; ô trống là None.

    Số nguyên viết không có phần thập phân (0 -> '0').
    """
    value = cell.value
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, datetime):
        value = value.date()
    return str(value).strip() or None


def _revision_index(cell) -> str | None:
    """Chuẩn hoá index số viết có số 0 ở đầu (ví dụ `'00'` -> `'0'`, `'02'` -> `'2'`)."""
    value = _text(cell)
    if value is not None and re.fullmatch(r"[0-9]+", value):
        return str(int(value))
    return value


def _displayed_text(cell) -> str | None:
    """Như _text, nhưng số trong ô định dạng toàn số 0 (ví dụ `00000000`)
    giữ các số 0 ở đầu như khi xem trong Excel.
    """
    text = _text(cell)
    if isinstance(cell.value, (int, float)) and re.fullmatch("0+", cell.number_format):
        return text.zfill(len(cell.number_format))
    return text


def _integer(value: object) -> int | None:
    if type(value) is int:
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and re.fullmatch(r"\s*[0-9]+\s*", value):
        return int(value)
    return None


def _date(value: object) -> date | None:
    """Ô Excel định dạng ngày; chữ hay số thường không được coi là ngày."""
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


def _send_date(sheet: Worksheet, column: int) -> date | None:
    day, month, year = (_integer(sheet.cell(row, column).value) for row in (7, 8, 9))
    if day is None or month is None or year is None or not 0 <= year <= 99:
        return None
    try:
        return date(2000 + year, month, day)
    except ValueError:
        return None
