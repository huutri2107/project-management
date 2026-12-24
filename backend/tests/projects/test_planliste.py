"""Module đọc file Planliste (không cần database)."""

from collections import Counter
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook
from planliste_factory import PROJECT_ID, planliste_bytes

from app.projects.planliste import Item, Planliste, PlanlisteError, read_drawing_update, read_planliste


def test_hidden_headings_only_are_skipped_on_import_and_update():
    book = load_workbook(BytesIO(planliste_bytes({"A27": "Hidden title"})))
    sheet = book["DOCUMENTLIST"]
    sheet.row_dimensions[27].hidden = True
    sheet.row_dimensions[32].hidden = True
    data = BytesIO()
    book.save(data)
    content = data.getvalue()
    for plan in (read_planliste(content), read_drawing_update(content, PROJECT_ID)):
        assert [s.excel_row for s in plan.sections] == [30, 33, 34]
        assert [d.drawing_code for d in plan.drawings] == ["CODE-1", "CODE-2"]


@pytest.fixture(scope="module")
def sample(sample_xlsm: Path) -> Planliste:
    return read_planliste(sample_xlsm.read_bytes())


def test_sample_project(sample: Planliste) -> None:
    assert sample.project_id == "P26_MZT09_U5L2-HBN"
    assert sample.project_name == "Haltestelle Barmbek Nord"
    assert sample.start_date == date(2026, 3, 6)
    assert sample.recipient == "Ed. Züblin AG"
    assert sample.warnings == []


def test_sample_drawings(sample: Planliste) -> None:
    assert len(sample.drawings) == 190
    assert len({d.drawing_code for d in sample.drawings}) == 190

    first = sample.drawings[0]
    assert (first.drawing_code, first.excel_row, first.section) == ("1_R_021_5_P_237_0070", 32, "R(021)01.1")

    assert Counter(d.section for d in sample.drawings).keys() == {"R(021)01.1", "R(021)01.2", "R(021)02-07"}
    assert not set(range(214, 224)) & {d.excel_row for d in sample.drawings}
    # Dòng ẩn trong Excel (27) bị bỏ qua; tiêu đề lặp liền nhau (214-223) chỉ giữ một dòng
    assert sample.skipped_rows == []
    assert [(section.excel_row, section.name) for section in sample.sections] == [
        (25, "BEWEHRUNGSPLÄNE"),
        (29, "Haltestelle Barmbek Nord"),
        (30, "R(021)01.1"),
        (119, "Haltestelle Barmbek Nord"),
        (120, "R(021)01.2"),
        (214, "Bewehrung Block R(021)01.2"),
        (225, "R(021)02-07"),
    ]


def test_sample_sends(sample: Planliste) -> None:
    assert [send.versand_nr for send in sample.sends] == list(range(1, 42))

    first = sample.sends[0]
    assert (first.submission_date, first.status, first.format, first.channel) == (date(2026, 3, 6), "V", "S", "M")
    assert sample.sends[-1].submission_date == date(2026, 12, 8)

    # Lần gửi không có bản vẽ nào vẫn được nạp
    assert [send.versand_nr for send in sample.sends if not send.items] == [3, 4, 16]
    indexes = Counter(item.revision_index for send in sample.sends for item in send.items)
    assert indexes == {"0": 250, "a": 15, "b": 6, "c": 3}


def test_small_file() -> None:
    result = read_planliste(planliste_bytes())
    assert result.project_id == PROJECT_ID
    assert [(d.drawing_code, d.excel_row, d.section) for d in result.drawings] == [
        ("CODE-1", 32, "R(1)01.1"),
        ("CODE-2", 35, "R(1)01.2"),
    ]
    # Dòng chữ không có mã ở cột A trở thành dòng tiêu đề, không còn bị bỏ qua
    assert [(row.excel_row, row.name) for row in result.sections] == [
        (30, "R(1)01.1"),
        (33, "Ghi chú không có mã"),
        (34, "R(1)01.2"),
    ]
    assert result.skipped_rows == []
    assert [(send.versand_nr, send.items) for send in result.sends] == [(1, [Item(32, "0")]), (2, [])]
    assert result.warnings == []


def test_values_are_stripped_and_stored_as_text() -> None:
    result = read_planliste(
        planliste_bytes({"B2": "  TEST_P1  ", "C32": " CODE-1 ", "A32": " Plan ", "G32": 0.0, "G35": " b "})
    )
    assert result.project_id == "TEST_P1"
    assert result.drawings[0].drawing_code == "CODE-1"
    assert result.drawings[0].drawing_name == "Plan"
    assert result.sends[0].items == [Item(32, "0"), Item(35, "b")]


def test_zero_padded_number_format() -> None:
    """Mã dạng số giữ số 0 ở đầu như trong Excel; ô index thì 0 luôn là '0'."""
    workbook = load_workbook(BytesIO(planliste_bytes({"C32": 308085})))
    sheet = workbook["DOCUMENTLIST"]
    sheet["C32"].number_format = "00000000"
    sheet["G32"].number_format = "00"
    buffer = BytesIO()
    workbook.save(buffer)

    result = read_planliste(buffer.getvalue())
    assert result.drawings[0].drawing_code == "00308085"
    assert result.sends[0].items == [Item(32, "0")]


def test_zero_padded_text_indexes_are_normalized() -> None:
    result = read_planliste(planliste_bytes({"G32": "00", "G35": "02"}))
    assert result.sends[0].items == [Item(32, "0"), Item(35, "2")]


def test_empty_send_metadata_uses_defaults_with_warning() -> None:
    result = read_planliste(planliste_bytes({"G15": None, "G16": None, "H17": None}))
    assert (result.sends[0].status, result.sends[0].format, result.sends[0].channel) == ("V", "S", "M")
    assert (result.sends[1].status, result.sends[1].format, result.sends[1].channel) == ("P", "H", "M")
    assert any("Status" in warning and "G" in warning for warning in result.warnings)
    assert any("Format" in warning and "G" in warning for warning in result.warnings)
    assert any("Ausgabe" in warning and "H" in warning for warning in result.warnings)


def test_formula_code_row_with_a_name_is_reported_as_skipped() -> None:
    result = read_planliste(planliste_bytes({"A36": "Dòng công thức", "C36": '="X"'}))
    assert len(result.drawings) == 2
    assert (36, "Dòng công thức") in [(row.excel_row, row.text) for row in result.skipped_rows]


def test_non_date_start_date_is_left_empty_with_warning() -> None:
    result = read_planliste(planliste_bytes({"B4": "Maerz 2026"}))
    assert result.start_date is None
    assert any("B4" in warning for warning in result.warnings)


def test_ignored_index_cells_are_reported() -> None:
    result = read_planliste(planliste_bytes({"G33": "0", "I32": "a"}))
    assert len(result.sends) == 2
    assert any("G33" in warning for warning in result.warnings)
    assert any("I32" in warning for warning in result.warnings)


def errors_of(content: bytes) -> str:
    with pytest.raises(PlanlisteError) as excinfo:
        read_planliste(content)
    return str(excinfo.value)


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"B2": None}, "B2"),
        ({"B2": "   "}, "B2"),
        ({"B2": "P26/A"}, "must not contain '/'"),
        ({"C35": "CODE-1"}, "CODE-1 appears more than once, on rows 32, 35"),
        ({"G8": 13}, "Column G: invalid submission date"),
        ({"G7": 31, "G8": 2}, "Column G: invalid submission date"),
        ({"H7": None}, "Column H: invalid submission date"),
        ({"G9": 2026}, "Column G: invalid submission date"),
        ({"G15": "X"}, "found 'X'"),
        ({"G16": "X"}, "found 'X'"),
        ({"H17": "X"}, "found 'X'"),
        ({"G32": "A"}, "Cell G32: index"),
        ({"G32": "0.1"}, "Cell G32: index"),
        ({"G6": "Nr"}, "Cell G6"),
        ({"H6": 1}, "Versand Nr 1 appears in both column G and column H"),
    ],
)
def test_invalid_data_is_rejected(changes: dict, expected: str) -> None:
    assert expected in errors_of(planliste_bytes(changes))


def test_all_errors_are_reported_together() -> None:
    message = errors_of(planliste_bytes({"B2": None, "G15": "X", "H8": 13}))
    assert "B2" in message and "G15" in message and "Column H" in message


def test_missing_sheet() -> None:
    assert 'no sheet "DOCUMENTLIST"' in errors_of(planliste_bytes(sheet_name="Sheet1"))


@pytest.mark.parametrize("content", [b"", b"khong phai excel"])
def test_unreadable_file(content: bytes) -> None:
    assert "Could not read the file" in errors_of(content)


def test_sample_file_is_not_modified(sample_xlsm: Path) -> None:
    before = sample_xlsm.read_bytes()
    read_planliste(before)
    assert sample_xlsm.read_bytes() == before
