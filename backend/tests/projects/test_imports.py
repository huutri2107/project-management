"""API tạo dự án từ file Excel."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.config import get_settings
from app.core.db import connect
from app.projects import project_import
from app.projects.planliste import read_planliste

SAMPLE_ID = "P26_MZT09_U5L2-HBN"
TABLES = ("projects", "drawings", "submissions", "submission_items")


def upload(client: TestClient, step: str, content: bytes, name: str = "plan.xlsm"):
    return client.post(f"/api/projects/import/{step}", files={"file": (name, content)})


def query(sql: str, *params: object) -> list[dict]:
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def row_counts() -> list[int]:
    return [query(f"SELECT count(*) AS n FROM {table}")[0]["n"] for table in TABLES]


def stored_files() -> list[Path]:
    return [path for path in get_settings().data_dir.rglob("*") if path.is_file()]


def test_preview_writes_nothing(database: str, client: TestClient, sample_xlsm: Path) -> None:
    response = upload(client, "preview", sample_xlsm.read_bytes())

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["project_id"] == SAMPLE_ID
    assert body["project_name"] == "Haltestelle Barmbek Nord"
    assert (body["drawing_count"], len(body["drawings"]), body["submission_count"]) == (190, 190, 41)
    assert body["drawings"][0] == {
        "excel_row": 32,
        "drawing_code": "1_R_021_5_P_237_0070",
        "drawing_name": "Bewehrung Block R(021)01.1 Sohle BA1 - Untere Lage - Grundriss",
        "section": "R(021)01.1",
    }
    assert [row["excel_row"] for row in body["skipped_rows"]] == [119, *range(214, 224)]
    assert body["warnings"] == []
    assert row_counts() == [0, 0, 0, 0]
    assert stored_files() == []


def test_confirm_saves_the_sample_file(database: str, client: TestClient, sample_xlsm: Path) -> None:
    content = sample_xlsm.read_bytes()
    response = upload(client, "confirm", content)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["project_id"] == SAMPLE_ID
    assert (body["drawing_count"], body["submission_count"], body["item_count"]) == (190, 41, 274)
    assert [row["excel_row"] for row in body["skipped_rows"]] == [119, *range(214, 224)]
    assert row_counts() == [1, 190, 41, 274]

    [project] = query("SELECT * FROM projects")
    assert (project["start_date"], project["recipient"]) == (date(2026, 3, 6), "Ed. Züblin AG")
    [template] = stored_files()
    assert template == project_import.template_file(SAMPLE_ID)
    assert template.read_bytes() == content

    [drawing] = query("SELECT * FROM drawings WHERE drawing_code = '1_R_021_5_P_237_0070'")
    assert drawing["section"] == "R(021)01.1"
    # Thứ tự id là thứ tự dòng trong file
    in_file = [d.drawing_code for d in read_planliste(content).drawings]
    assert [row["drawing_code"] for row in query("SELECT drawing_code FROM drawings ORDER BY drawing_id")] == in_file

    [first] = query("SELECT * FROM submissions WHERE versand_nr = 1")
    assert (first["submission_date"], first["status"], first["format"], first["channel"]) == (
        date(2026, 3, 6), "V", "S", "M",
    )
    indexes = query("SELECT revision_index, count(*) AS n FROM submission_items GROUP BY 1 ORDER BY 1")
    assert [(row["revision_index"], row["n"]) for row in indexes] == [("0", 250), ("a", 15), ("b", 6), ("c", 3)]

    # Ô giao giữa dòng bản vẽ và cột gửi phải vào đúng lần gửi: so với công thức ở cột D của file
    latest = query(
        "SELECT DISTINCT ON (d.drawing_id) d.drawing_code, i.revision_index FROM submission_items i"
        " JOIN submissions s USING (submission_id) JOIN drawings d USING (drawing_id)"
        " ORDER BY d.drawing_id, s.versand_nr DESC"
    )
    assert {row["drawing_code"]: row["revision_index"] for row in latest} == excel_current_indexes(sample_xlsm)


def excel_current_indexes(path: Path) -> dict[str, str]:
    """Cột D (Aktueller Index) do chính Excel tính, theo mã bản vẽ; bỏ dòng chưa gửi."""
    from openpyxl import load_workbook

    sheet = load_workbook(path, read_only=True, data_only=True)["DOCUMENTLIST"]
    values = sheet.iter_rows(min_row=32, max_row=275, min_col=3, max_col=4, values_only=True)
    return {code: str(index) for code, index in values if code is not None and index not in (None, "")}


@pytest.mark.parametrize("step", ["preview", "confirm"])
def test_duplicate_project_is_rejected(database: str, client: TestClient, step: str) -> None:
    assert upload(client, "confirm", planliste_bytes()).status_code == 201
    before = (row_counts(), [(file, file.read_bytes()) for file in stored_files()])

    response = upload(client, step, planliste_bytes({"B2": f" {PROJECT_ID} ", "C35": "CODE-3"}))

    assert response.status_code == 409
    assert PROJECT_ID in response.json()["detail"]
    assert (row_counts(), [(file, file.read_bytes()) for file in stored_files()]) == before


def test_stored_file_name_comes_from_the_project_id(database: str, client: TestClient) -> None:
    assert upload(client, "confirm", planliste_bytes({"B2": "..\\a b"}), "Plan.XLSX").status_code == 201
    [template] = stored_files()
    assert template == project_import.template_file("..\\a b")
    assert template.parent == get_settings().data_dir / "templates"


def test_failure_while_saving_keeps_nothing(
    database: str, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError("lỗi giữa chừng")

    # Dự án và bản vẽ đã insert, file đã ghi, rồi lỗi ở lịch sử gửi
    monkeypatch.setattr(project_import, "_insert_sends", fail)
    with pytest.raises(RuntimeError):
        upload(client, "confirm", planliste_bytes())

    assert row_counts() == [0, 0, 0, 0]
    assert stored_files() == []


@pytest.mark.parametrize("step", ["preview", "confirm"])
def test_invalid_file_is_rejected(database: str, client: TestClient, step: str) -> None:
    response = upload(client, step, planliste_bytes({"G32": "X", "G15": None}))

    assert response.status_code == 422
    assert "G32" in response.json()["detail"] and "G15" in response.json()["detail"]
    assert row_counts() == [0, 0, 0, 0]
    assert stored_files() == []


@pytest.mark.parametrize("step", ["preview", "confirm"])
def test_database_down(client: TestClient, step: str) -> None:
    response = upload(client, step, planliste_bytes())
    assert response.status_code == 503
    assert stored_files() == []


def test_delete_project_removes_everything_and_allows_reimport(database: str, client: TestClient) -> None:
    content = planliste_bytes()
    assert upload(client, "confirm", content).status_code == 201
    assert upload(client, "confirm", planliste_bytes({"B2": "TEST_OTHER"})).status_code == 201
    other = project_import.template_file("TEST_OTHER")
    kept = [count // 2 for count in row_counts()]

    response = client.delete(f"/api/projects/{PROJECT_ID}")

    assert response.status_code == 204, response.text
    assert row_counts() == kept
    assert [row["project_id"] for row in query("SELECT project_id FROM projects")] == ["TEST_OTHER"]
    assert stored_files() == [other]
    assert client.delete(f"/api/projects/{PROJECT_ID}").status_code == 404
    assert upload(client, "confirm", content).status_code == 201
