from io import BytesIO

from openpyxl import load_workbook
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.db import connect
from app.projects.template_sources import template_file

URL = f"/api/projects/{PROJECT_ID}"


def upload(client, path, content):
    return client.post(path, files={"file": ("plan.xlsx", content)})


def test_recover_only_original_without_reimporting_history(database, client):
    original = planliste_bytes({"AV32": "Keep original note"})
    assert upload(client, "/api/projects/import/confirm", original).status_code == 201
    with connect() as conn:
        conn.execute("DELETE FROM project_planlistes WHERE project_id = %s", (PROJECT_ID,))
    template_file(PROJECT_ID).unlink()
    before = client.get(URL).json()
    assert before["has_original_planliste"] is False
    drawing = before["drawings"][0]
    assert client.patch(f"/api/drawings/{drawing['drawing_id']}", json={
        "drawing_code": "UPDATED", "drawing_name": "Renamed",
    }).status_code == 200
    assert client.post(URL + "/drawings", json={"drawing_code": "NEW"}).status_code == 201
    assert client.post(URL + "/submissions", json={
        "submission_date": "2026-04-01", "status": "V", "format": "S", "channel": "M",
        "drawing_ids": [drawing["drawing_id"]],
        "revised_ids": [drawing["drawing_id"]],
    }).status_code == 201
    current = client.get(URL).json()
    sends = client.get(URL + "/submissions").json()
    items = client.get(URL + "/submission-items").json()
    restore = URL + "/restore-planliste"
    assert upload(client, restore, planliste_bytes({"B2": "OTHER"})).status_code == 422
    assert upload(client, restore, b"bad file").status_code == 422
    assert upload(client, restore, original).status_code == 204
    assert upload(client, restore, planliste_bytes()).status_code == 409
    assert client.get(URL).json() == current | {"has_original_planliste": True}
    assert client.get(URL + "/submissions").json() == sends
    assert client.get(URL + "/submission-items").json() == items
    result = client.get(URL + "/planliste.xlsx")
    assert result.status_code == 200
    sheet = load_workbook(BytesIO(result.content))["DOCUMENTLIST"]
    assert (sheet["C32"].value, sheet["A32"].value, sheet["AV32"].value) == ("UPDATED", "Renamed", "Keep original note")
    assert (sheet["I6"].value, sheet["I32"].value) == (3, "a")
    assert "NEW" in [cell.value for cell in sheet["C"]]
    with connect() as conn:
        assert conn.execute("SELECT original FROM project_planlistes").fetchone()["original"] == original
    assert client.delete(URL).status_code == 204
    with connect() as conn:
        assert conn.execute("SELECT 1 FROM project_planlistes").fetchone() is None
