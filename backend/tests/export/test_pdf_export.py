"""Xuất PDF (task 07): ô nào ghi gì, tên file và các lỗi.

Phần mở file bằng LibreOffice chỉ chạy được trong image Docker nên được thay bằng hàm giả.
"""

from datetime import date
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.config import get_settings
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
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Thay bước LibreOffice; ghi lại job mà nó nhận được."""
    received: list[dict] = []

    def fake_render(template: Path, job: dict) -> bytes:
        received.append(job)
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
    client: TestClient, project: dict[int, int], jobs: list[dict]
) -> None:
    response = client.get(f"/api/submissions/{project[1]}/pdf")

    assert response.status_code == 200
    assert response.content == b"%PDF-test"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == f"attachment; filename*=UTF-8''{PROJECT_ID}_Versand01.pdf"
    assert jobs[0]["send_count"] == 1
    assert {column for _, column, _ in jobs[0]["cells"]} == {5, 7}  # chỉ cột E và G


def test_unknown_submission(client: TestClient, project: dict[int, int], jobs: list[dict]) -> None:
    assert client.get("/api/submissions/999999/pdf").status_code == 404
    assert jobs == []


def test_missing_template_file(client: TestClient, project: dict[int, int], jobs: list[dict]) -> None:
    template_file(PROJECT_ID).unlink()

    response = client.get(f"/api/submissions/{project[1]}/pdf")

    assert response.status_code == 409
    assert PROJECT_ID in response.json()["detail"]
    assert jobs == []


def test_rows_are_found_by_drawing_code(client: TestClient, project: dict[int, int], jobs: list[dict]) -> None:
    """Hai bản vẽ đổi chỗ, một bản chuyển sang dòng khác: ô vẫn ghi vào đúng dòng của mã."""
    template_file(PROJECT_ID).write_bytes(planliste_bytes({"C32": "CODE-2", "C35": None, "C37": "CODE-1"}))

    response = client.get(f"/api/submissions/{project[1]}/pdf")

    assert response.status_code == 200
    cells = {(row, column): value for row, column, value in jobs[0]["cells"]}
    # Lần gửi 1 chỉ có CODE-1
    assert (cells[(37, 7)], cells[(37, 5)], cells[(32, 5)]) == (0, "V", "-")
    assert (32, 7) not in cells


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"C35": "CODE-X"}, "not found in column C of the original Excel file: 1. For example, CODE-2."),
        ({"C37": "CODE-2"}, "CODE-2 appears more than once in column C of the original Excel file, on rows 35, 37."),
    ],
)
def test_missing_or_duplicated_drawing_code(
    client: TestClient, project: dict[int, int], jobs: list[dict], changes: dict, expected: str
) -> None:
    template_file(PROJECT_ID).write_bytes(planliste_bytes(changes))

    response = client.get(f"/api/submissions/{project[1]}/pdf")

    assert response.status_code == 409
    assert expected in response.json()["detail"]
    assert jobs == []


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
