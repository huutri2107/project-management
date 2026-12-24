"""Xuất PDF (task 07): ô nào ghi gì, tên file và các lỗi.

Phần mở file bằng LibreOffice chỉ chạy được trong image Docker nên được thay bằng hàm giả.
"""

from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.config import get_settings
from app.core.db import connect
from app.export import pdf_export
from app.export.pdf_export import send_cells
from app.projects.planliste import read_drawing_codes, read_planliste
from app.projects.project_import import save_project, template_file


def test_example_case_cells() -> None:
    """Ca chuẩn trong ảnh: chỉ lần gửi 01 ngày 12/12/2026, bản vẽ ở dòng 32."""
    send = {"versand_nr": 1, "submission_date": date(2026, 12, 12), "status": "V", "format": "S", "channel": "M"}
    item = {"versand_nr": 1, "status": "V", "drawing_code": "A", "revision_index": "0"}

    cells = {(row, column): value for row, column, value in send_cells([send], [item], {"A": 32, "B": 33})}

    assert cells == {
        (6, 7): 1, (7, 7): 12, (8, 7): 12, (9, 7): 26, (15, 7): "V", (16, 7): "S", (17, 7): "M",
        (32, 7): 0,
        (32, 5): "V", (33, 5): "-",
    }


def test_column_follows_versand_nr_and_status_follows_latest_send() -> None:
    sends = [
        {"versand_nr": nr, "submission_date": date(2027, 1, 5), "status": status, "format": "H", "channel": "P"}
        for nr, status in ((1, "V"), (43, "F"))
    ]
    items = [
        {"versand_nr": 1, "status": "V", "drawing_code": "A", "revision_index": "0"},
        {"versand_nr": 43, "status": "F", "drawing_code": "A", "revision_index": "a"},
    ]

    cells = {(row, column): value for row, column, value in send_cells(sends, items, {"A": 32})}

    assert cells[(6, 49)] == 43  # G là cột 7, lần gửi 43 ở cột thứ 43 kể từ G
    assert cells[(32, 49)] == "a"
    assert cells[(32, 5)] == "F"


def test_drawing_codes_are_read_like_the_importer_reads_them() -> None:
    content = planliste_bytes()

    codes = read_drawing_codes(content)

    for drawing in read_planliste(content).drawings:
        assert codes[drawing.excel_row] == drawing.drawing_code


@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[bytes]:
    """Capture the actual Excel workbook sent to LibreOffice."""
    received = []

    def fake_render(workbook: bytes, suffix: str) -> bytes:
        received.append(workbook)
        return b"%PDF-test"

    monkeypatch.setattr(pdf_export, "_render", fake_render)
    return received


@pytest.fixture
def project(database: str) -> dict[int, int]:
    """Dự án mẫu có 2 lần gửi; trả về {versand_nr: submission_id}."""
    content = planliste_bytes()
    with psycopg.connect(database, row_factory=psycopg.rows.dict_row) as conn:
        save_project(conn, read_planliste(content), content)
        rows = conn.execute("SELECT versand_nr, submission_id FROM submissions").fetchall()
    return {row["versand_nr"]: row["submission_id"] for row in rows}


def test_download_contains_sends_up_to_the_chosen_one(
    client: TestClient, project: dict[int, int], jobs: list[bytes]
) -> None:
    response = client.get(f"/api/submissions/{project[1]}/pdf")

    assert response.status_code == 200
    assert response.content == b"%PDF-test"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == f"attachment; filename*=UTF-8''{PROJECT_ID}_Planliste_001.pdf"
    assert jobs == [client.get(f"/api/submissions/{project[1]}/xlsx").content]
    sheet = load_workbook(BytesIO(jobs[0]))["DOCUMENTLIST"]
    assert (sheet["G6"].value, sheet["H6"].value) == (1, None)
    assert (sheet["G32"].value, sheet["E32"].value) == (0, "V")
    assert all(sheet[f"G{row}"].font.color.rgb == "FFFF0000" for row in (6, 7, 8, 9, 15, 16, 17, 32))


def test_done_exports_selected_drawings_in_next_slot(database, client, project, jobs):
    today = datetime.now(timezone.utc).date()
    with psycopg.connect(database) as conn:
        conn.execute("UPDATE submissions SET submission_date = %s", (today,))
        conn.execute(
            "INSERT INTO submission_items (submission_id, drawing_id, revision_index) "
            "SELECT %s, drawing_id, 'a' FROM drawings WHERE drawing_code='CODE-2'", (project[2],)
        )
    path = f"/api/submissions/{project[2]}"
    assert client.post(path + "/done", json={
        "utc_offset_minutes": 0, "expected_ids": [project[1], project[2]], "done_ids": [],
    }).status_code == 200
    excel = client.get(path + "/xlsx")
    pdf = client.get(path + "/pdf")
    assert excel.status_code == pdf.status_code == 200
    assert "_Planliste_001." in excel.headers["content-disposition"]
    assert pdf.headers["content-disposition"].endswith("_Planliste_001.pdf")
    for payload in (excel.content, jobs[0]):
        sheet = load_workbook(BytesIO(payload))["DOCUMENTLIST"]
        assert [sheet[cell].value for cell in ("G6", "G15", "G32", "G35", "H6")] == [1, "P", None, "a", None]


def test_submission_48_highlights_codes_in_print_excel_and_pdf(database, client, project, jobs):
    with psycopg.connect(database) as conn:
        last_id = conn.execute(
            """INSERT INTO submissions (project_id,versand_nr,submission_date,status,format,channel)
               SELECT %s,n,date '2026-11-07' + n,'V','S','M' FROM generate_series(3,48) n
               RETURNING submission_id""", (PROJECT_ID,)
        ).fetchall()[-1][0]

    printed = client.get(f"/api/projects/{PROJECT_ID}/planliste.xlsx")
    excel = client.get(f"/api/submissions/{last_id}/xlsx")
    pdf = client.get(f"/api/submissions/{last_id}/pdf")
    assert printed.status_code == excel.status_code == pdf.status_code == 200
    assert jobs == [excel.content]
    for content in (printed.content, excel.content):
        sheet = load_workbook(BytesIO(content))["DOCUMENTLIST"]
        assert [sheet[f"BB{row}"].value for row in (6, 15, 16, 17)] == [48, "V", "S", "M"]
        for row in (6, 7, 8, 9, 15, 16, 17):
            assert sheet[f"BB{row}"].font.color.rgb == "FFFF0000"
            assert sheet[f"BA{row}"].font.color != sheet[f"BB{row}"].font.color


def test_unknown_submission(client: TestClient, project: dict[int, int], jobs: list[bytes]) -> None:
    assert client.get("/api/submissions/999999/pdf").status_code == 404
    assert jobs == []


def test_pdf_after_disk_loss_and_drawing_edits(client, project, jobs):
    template_file(PROJECT_ID).unlink()
    url = f"/api/projects/{PROJECT_ID}"
    drawing = client.get(url).json()["drawings"][0]
    assert client.patch(f"/api/drawings/{drawing['drawing_id']}", json={
        "drawing_code": "CHANGED", "drawing_name": "New name"
    }).status_code == 200
    assert client.post(url + "/drawings", json={
        "drawing_code": "NEW", "after_drawing_id": drawing["drawing_id"]
    }).status_code == 201
    assert client.get(f"/api/submissions/{project[1]}/pdf").status_code == 200
    sheet = load_workbook(BytesIO(jobs[0]))["DOCUMENTLIST"]
    assert (sheet["C32"].value, sheet["A32"].value, sheet["G32"].value) == ("CHANGED", "New name", 0)
    assert (sheet["C33"].value, sheet["G33"].value) == ("NEW", None)


@pytest.mark.parametrize("changes", [
    {"C32": "CODE-2", "C35": None, "C37": "CODE-1"},
    {"C35": "CODE-X"}, {"C37": "CODE-2"},
])
def test_modified_disk_copy_cannot_replace_stored_original(client, project, jobs, changes):
    template_file(PROJECT_ID).write_bytes(planliste_bytes(changes))
    assert client.get(f"/api/submissions/{project[1]}/pdf").status_code == 200
    sheet = load_workbook(BytesIO(jobs[0]))["DOCUMENTLIST"]
    assert (sheet["C32"].value, sheet["G32"].value) == ("CODE-1", 0)
    assert (sheet["C35"].value, sheet["G35"].value) == ("CODE-2", None)


def test_project_planliste_excel_keeps_the_template_and_current_sheet(
    client: TestClient, project: dict[int, int]
) -> None:
    content = planliste_bytes()
    parsed = read_planliste(content)
    template = template_file(PROJECT_ID)
    template.write_bytes(content)

    response = client.get(f"/api/projects/{PROJECT_ID}/planliste.xlsx")

    assert response.status_code == 200
    assert response.headers["content-disposition"] == f"attachment; filename*=UTF-8''{PROJECT_ID}_Planliste_002.xlsx"
    assert template.read_bytes() == content
    sheet = load_workbook(BytesIO(response.content))["DOCUMENTLIST"]
    # Keep row 31 as a spacer so the first drawing is still importable at row 32.
    assert [sheet[f"A{row}"].value for row in range(30, 36)] == [
        "R(1)01.1", None, parsed.drawings[0].drawing_name, "Ghi chú không có mã",
        "R(1)01.2", parsed.drawings[1].drawing_name,
    ]
    assert [sheet[f"C{row}"].value for row in range(30, 36)] == [None, None, "CODE-1", None, None, "CODE-2"]
    assert sheet["D32"].value == '=IFERROR(LOOKUP(2,1/($G32:$AU32<>""),$G32:$AU32),"")'
    assert (sheet["E32"].value, sheet["E35"].value) == ("V", "-")
    assert (sheet["G32"].value, sheet["H32"].value) == (0, None)
    assert (sheet["G6"].value, sheet["H6"].value) == (1, 2)
    assert (sheet["G15"].value, sheet["H15"].value) == ("V", "P")
    assert sheet["C40"].value == "=COUNTA(C29:C39)"


def test_project_filename_follows_highest_exported_number(database, client, project):
    path = f"/api/projects/{PROJECT_ID}/planliste.xlsx"
    with psycopg.connect(database) as conn:
        conn.execute("UPDATE submissions SET versand_nr=46 WHERE submission_id=%s", (project[2],))
    assert client.get(path).headers["content-disposition"].endswith("_Planliste_046.xlsx")
    with psycopg.connect(database) as conn:
        conn.execute("DELETE FROM submissions WHERE project_id=%s", (PROJECT_ID,))
    assert client.get(path).headers["content-disposition"].endswith("_Planliste.xlsx")


def test_project_planliste_excel_reflects_sheet_edits(
    client: TestClient, project: dict[int, int]
) -> None:
    template_file(PROJECT_ID).write_bytes(planliste_bytes())
    detail = client.get(f"/api/projects/{PROJECT_ID}").json()
    section_id = detail["sections"][0]["section_id"]
    drawing = detail["drawings"][0]
    assert client.patch(f"/api/sections/{section_id}", json={"name": "Block X"}).status_code == 200
    assert (
        client.patch(
            f"/api/drawings/{drawing['drawing_id']}",
            json={"drawing_code": drawing["drawing_code"], "drawing_name": "Đã đổi tên"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/projects/{PROJECT_ID}/drawings",
            json={"drawing_code": "NEW", "drawing_name": "Bản vẽ mới", "after_section_id": section_id},
        ).status_code
        == 201
    )

    sheet = load_workbook(BytesIO(client.get(f"/api/projects/{PROJECT_ID}/planliste.xlsx").content))[
        "DOCUMENTLIST"
    ]
    parsed = read_planliste(planliste_bytes())

    assert [sheet[f"A{row}"].value for row in range(30, 37)] == [
        "Block X",
        None,
        "Bản vẽ mới",
        "Đã đổi tên",
        "Ghi chú không có mã",
        "R(1)01.2",
        parsed.drawings[1].drawing_name,
    ]
    assert [sheet[f"C{row}"].value for row in range(30, 37)] == [
        None,
        None,
        "NEW",
        drawing["drawing_code"],
        None,
        None,
        "CODE-2",
    ]


@pytest.mark.parametrize("path", [
    "/api/projects/{project}/planliste.xlsx",
    "/api/projects/{project}/monthly-planliste.xlsx?month=2026-03",
    "/api/submissions/{submission}/xlsx",
])
def test_company_columns_follow_original_drawings(client, project, path):
    original = planliste_bytes({
        "AV32": "Private A", "AV35": "Private B", "BL35": "Check B",
        "AW32": '=RIGHT(C32,4)&$AV$35', "AW35": '=RIGHT(C35,4)&$AV$35',
        "AX31": "Company spacer", "AZ40": "=SUM(AV32:AV35)",
    })
    template = template_file(PROJECT_ID)
    # Simulate a legacy project whose original exists only on the server disk.
    with connect() as conn:
        conn.execute("DELETE FROM project_planlistes WHERE project_id = %s", (PROJECT_ID,))
    template.write_bytes(original)
    drawing = client.get(f"/api/projects/{PROJECT_ID}").json()["drawings"][0]
    assert client.patch(
        f"/api/drawings/{drawing['drawing_id']}",
        json={"drawing_code": "RENAMED", "drawing_name": "Updated"},
    ).status_code == 200
    assert client.post(
        f"/api/projects/{PROJECT_ID}/drawings",
        json={"drawing_code": "NEW", "drawing_name": "Added", "after_drawing_id": drawing["drawing_id"]},
    ).status_code == 201
    response = client.get(path.format(project=PROJECT_ID, submission=project[1]))
    assert response.status_code == 200
    sheet = load_workbook(BytesIO(response.content))["DOCUMENTLIST"]
    assert sheet["AX31"].value == "Company spacer"
    assert (sheet["C32"].value, sheet["AV32"].value) == ("RENAMED", "Private A")
    assert (sheet["C33"].value, sheet["AV33"].value) == ("NEW", None)
    assert sheet["AW32"].value == '=RIGHT(C32,4)&$AV$36'
    assert sheet["AW33"].value is None
    assert (sheet["C36"].value, sheet["AV36"].value, sheet["BL36"].value) == ("CODE-2", "Private B", "Check B")
    assert sheet["AW36"].value == '=RIGHT(C36,4)&$AV$36'
    assert sheet["C41"].value == "=COUNTA(C29:C40)"
    assert sheet["AZ41"].value == "=SUM(AV32:AV36)"
    assert sheet["G32"].value == 0
    if "monthly" in path:
        assert sheet["A32"].fill.fgColor.rgb.endswith("FFFF00")
    assert template.read_bytes() == original


@pytest.mark.parametrize("legacy", [False, True])
def test_company_template_round_trip(sample_xlsm, legacy):
    from zipfile import ZipFile

    from app.export.planliste_workbook import build_workbook

    content = sample_xlsm.read_bytes()
    plan = read_planliste(content)
    sections = [dict(section_id=s.excel_row, name=s.name, template_name=s.name, sort_order=2*s.excel_row)
                for s in plan.sections]
    if legacy:
        sections.append(dict(section_id=27, name="BUILDING AREA/NAME",
                             template_name="BUILDING AREA/NAME", sort_order=54))
    drawings = [dict(drawing_id=d.excel_row, drawing_code=d.drawing_code, template_code=d.drawing_code,
                     drawing_name=d.drawing_name, sort_order=2*d.excel_row) for d in plan.drawings]
    drawings.append(dict(drawing_id=1000, drawing_code="ADD", drawing_name="New",
                         sort_order=247, template_code=None))
    sends = [vars(s) for s in plan.sends]
    sends.append(dict(versand_nr=42, submission_date=date(2026, 12, 17), status="V", format="S", channel="M"))
    ext, payload = build_workbook(content, sections, drawings, sends, [], send_cells)
    assert ext == "xlsm"
    with ZipFile(BytesIO(content)) as src, ZipFile(BytesIO(payload)) as out:
        assert out.testzip() is None
        assert b"x14:dataValidations" in out.read("xl/worksheets/sheet1.xml")
        assert "xl/calcChain.xml" not in out.namelist()
        for name in src.namelist():
            if name.startswith(("xl/media/", "xl/vba", "xl/worksheets/sheet2")):
                assert out.read(name) == src.read(name)
    before = load_workbook(BytesIO(content))["DOCUMENTLIST"]
    after = load_workbook(BytesIO(payload))["DOCUMENTLIST"]
    assert after["AV6"].value == 42
    assert after.row_dimensions[27].hidden
    assert after["A27"].value == before["A27"].value == "BUILDING AREA/NAME"
    assert sum(cell.value == "BUILDING AREA/NAME" for cell in after["A"]) == 1
    assert after["C124"].value == "ADD"
    assert after["AW124"].value is None
    assert after["BB124"].value == "=RIGHT(C124,4)"
    assert after["BC124"].value is None
    assert after["BE124"].value is None
    assert after["BF124"].value is None
    assert after["BC125"].value == "=BE125+$AY$121"
    assert after["BE125"].value == "=MAX($BE$122:BE124)+1"
    assert after["C278"].value == "=COUNTA(C29:C276)"
    assert "$AV$276" in str(after.print_area)
    for d in plan.drawings:
        old = d.excel_row
        row = old + (old >= 124)
        assert after.cell(row, 3).value == d.drawing_code
        for col in range(48, before.max_column + 1):
            cell = before.cell(old, col)
            exported = after.cell(row, col + 1)
            if cell.data_type != "f":
                assert exported.value == cell.value
            else:
                assert exported.data_type == "f"
                assert "#REF!" not in exported.value
    imported = read_planliste(payload)
    assert len(imported.drawings) == len(plan.drawings) + 1
    assert len(imported.sends) == 42


def test_project_planliste_excel_errors(client: TestClient, project: dict[int, int]) -> None:
    assert client.get("/api/projects/NOPE/planliste.xlsx").status_code == 404
    with connect() as conn:
        conn.execute("DELETE FROM project_planlistes WHERE project_id = %s", (PROJECT_ID,))
    template_file(PROJECT_ID).unlink()
    response = client.get(f"/api/projects/{PROJECT_ID}/planliste.xlsx")
    assert response.status_code == 409
    assert PROJECT_ID in response.json()["detail"]


@pytest.mark.parametrize("project_id", ["..", "..\\..\\x", "C:", "a*b?", "Ä" * 300])
def test_template_file_stays_in_templates(project_id: str) -> None:
    file = template_file(project_id)

    assert file.parent == get_settings().data_dir / "templates"
    assert len(file.name) < 100
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(b"x")


def test_template_file_differs_between_similar_ids() -> None:
    names = {template_file(project_id).name.lower() for project_id in ("A B", "A_B", "a_b")}
    assert len(names) == 3
