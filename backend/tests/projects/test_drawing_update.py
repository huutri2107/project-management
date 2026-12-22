import json
from io import BytesIO

from openpyxl import load_workbook
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.db import connect
from app.projects.planliste import EDIT_MARKER, read_planliste

URL = f"/api/projects/{PROJECT_ID}"


def upload(client, content, preview=None, matches=None, accept=False, remove=None):
    url = URL + "/drawing-update/"
    files = {"file": ("edit.xlsx", content)}
    if preview is None:
        return client.post(url + "preview", files=files)
    data = {"version": preview["version"], "matches": json.dumps(matches or {}), "accept": accept}
    if remove is not None:
        data["remove"] = json.dumps(remove)
    return client.post(url + "confirm", files=files, data=data)


def setup(client):
    original = planliste_bytes({"AV32": "Internal note"})
    assert client.post("/api/projects/import/confirm", files={"file": ("base.xlsx", original)}).status_code == 201
    with connect() as conn:
        conn.execute("""UPDATE submissions SET subject='Concrete', duration_days=5, additional_cost=true,
                        team_id=(SELECT team_id FROM teams WHERE team_name='Team 2'),
                        extra_charge_id='NT20', overtime=true, overtime_hours=34 WHERE versand_nr=1""")
        conn.execute("""INSERT INTO collecting_hours_files (submission_id, file_extension, original_name)
                        SELECT submission_id, 'xlsx', 'work.xlsx' FROM submissions WHERE versand_nr=1""")
    return original


def history():
    with connect() as conn:
        return [conn.execute(f"SELECT * FROM {table} ORDER BY submission_id").fetchall()
                for table in ("submissions", "submission_items", "collecting_hours_files")]


def test_edit_in_excel_and_preserve_history(database, client):
    original = setup(client)
    before = history()
    response = client.get(URL + "/planliste.xlsx?edit=true")
    book = load_workbook(BytesIO(response.content))
    sheet = book.active
    assert sheet["AW6"].value == EDIT_MARKER and sheet.column_dimensions["AW"].hidden
    sheet["C32"] = "RENUMBERED"
    sheet["A32"] = "New title"
    sheet["A30"] = "New section"
    sheet["G15"] = "F"
    sheet["G32"] = "invalid"
    sheet["G6"] = 2
    sheet.insert_rows(32)
    sheet["A32"] = "New drawing"
    sheet["C32"] = "NEW"
    output = BytesIO()
    book.save(output)
    payload = output.getvalue()
    info = upload(client, payload).json()
    assert info["missing"] == []
    assert info["changes"][1]["previous"]["drawing_code"] == "CODE-1"
    assert history() == before
    assert upload(client, payload, info, {32: None}).status_code == 200
    assert history() == before
    assert upload(client, payload, info, {32: None}).status_code == 409
    with connect() as conn:
        assert conn.execute("SELECT original FROM project_planlistes").fetchone()["original"] == original
    exported = client.get(URL + "/planliste.xlsx").content
    result = read_planliste(exported)
    assert [d.drawing_code for d in result.drawings] == ["NEW", "RENUMBERED", "CODE-2"]
    assert result.drawings[1].drawing_name == "New title"
    assert result.drawings[1].section == "New section"
    assert result.sends[0].items[0].excel_row == result.drawings[1].excel_row
    out = load_workbook(BytesIO(exported)).active
    assert out["AW6"].value == EDIT_MARKER and out["AV33"].value == "Internal note"


def test_print_planliste_rename_follows_drawing_into_past_submissions(database, client):
    setup(client)
    before = history()
    base = client.get(URL + "/planliste.xlsx").content
    payload = edit_file(base, {"A32": "New name", "C32": "NEW-CODE", "G32": None, "C38": "123", "A38": "Added"})
    info = upload(client, payload).json()
    assert info["verified"] and not info["missing"]
    assert info["changes"][0]["previous"]["drawing_code"] == "CODE-1"
    assert info["changes"][1]["auto_new"]
    assert upload(client, payload, info).status_code == 200
    assert history() == before
    sid = before[0][0]["submission_id"]
    sheet = load_workbook(BytesIO(client.get(f"/api/submissions/{sid}/xlsx").content)).active
    assert (sheet["A32"].value, sheet["C32"].value, sheet["G32"].value) == ("New name", "NEW-CODE", 0)


def test_different_history_requires_explicit_match_to_a_sent_drawing(database, client):
    setup(client)
    before = history()
    file = planliste_bytes({"C32": "B-100", "A32": "Updated", "G32": "a", "C35": None, "A35": None})
    info = upload(client, file).json()
    assert len(info["missing"]) == 2 and info["changes"][0]["previous"] is None
    assert upload(client, file, info).status_code == 422
    assert upload(client, file, info, {32: 99999}).status_code == 422
    assert upload(client, file, info, {32: None}).status_code == 422
    assert upload(client, file, info, {32: info["missing"][1]["id"]}).status_code == 422
    old_id = info["missing"][0]["id"]
    removed = [info["missing"][1]["id"]]
    assert upload(client, file, info, {32: old_id}).status_code == 422
    assert upload(client, file, info, {32: old_id}, remove=removed).json() == {"count": 1, "removed": 1}
    assert history() == before
    with connect() as conn:
        assert conn.execute("SELECT drawing_code FROM drawings WHERE drawing_id=%s", (old_id,)).fetchone()["drawing_code"] == "B-100"


def test_new_row_only_inherits_missing_drawing_history_by_explicit_match(database, client):
    setup(client)
    before = history()
    file = planliste_bytes({"A32": None, "C32": None, "G32": None, "A38": "Added", "C38": "123"})
    info = upload(client, file).json()
    assert info["missing"][0]["sent"]
    assert [(d["excel_row"], d["auto_new"]) for d in info["changes"]] == [(38, True)]
    assert not info["changes"][0]["matched_by_history"]
    old_id = info["missing"][0]["id"]
    assert upload(client, file, info).status_code == 422
    assert upload(client, file, info, remove=[old_id]).status_code == 422
    assert upload(client, file, info, {38: old_id}).json() == {"count": 2, "removed": 0}
    assert history() == before
    with connect() as conn:
        drawing = conn.execute("SELECT drawing_code, drawing_name FROM drawings JOIN submission_items USING (drawing_id)").fetchone()
        assert drawing == {"drawing_code": "123", "drawing_name": "Added"}


def test_only_removing_an_unsent_drawing_requires_exact_confirmation(database, client):
    setup(client)
    before = history()
    file = planliste_bytes({"A35": None, "C35": None})
    info = upload(client, file).json()
    assert not info["changes"] and not info["missing"][0]["sent"]
    assert upload(client, file, info).status_code == 422
    assert upload(client, file, info, remove=[99999]).status_code == 422
    assert upload(client, file, info, remove=[info["missing"][0]["id"]]).json() == {"count": 1, "removed": 1}
    assert history() == before
    assert [d.drawing_code for d in read_planliste(client.get(URL + "/planliste.xlsx").content).drawings] == ["CODE-1"]


def test_index_zero_auto_matches_while_empty_history_is_new(database, client):
    setup(client)
    before = history()
    file = planliste_bytes({"C32": "RENUMBERED", "C35": "NEW", "G35": "  "})
    info = upload(client, file).json()
    assert [(d["excel_row"], d["auto_new"]) for d in info["changes"]] == [(32, False), (35, True)]
    assert info["changes"][0]["matched_by_history"]
    assert info["changes"][0]["previous"]["drawing_code"] == "CODE-1"
    assert upload(client, file, info).status_code == 422
    removed = [info["missing"][0]["id"]]
    assert upload(client, file, info, remove=removed).json() == {"count": 2, "removed": 1}
    assert history() == before


def test_reject_other_project_duplicate_or_changed_file(database, client):
    setup(client)
    assert upload(client, planliste_bytes({"B2": "OTHER"})).status_code == 422
    assert upload(client, planliste_bytes({"C35": "CODE-1"})).status_code == 422
    info = upload(client, planliste_bytes()).json()
    assert upload(client, planliste_bytes({"A32": "Other"}), info).status_code == 409
    assert upload(client, planliste_bytes({"C32": None, "C35": None})).status_code == 422


def add_sends(start, end):
    with connect() as conn:
        return conn.execute(
            """INSERT INTO submissions (project_id,versand_nr,submission_date,status,format,channel)
               SELECT %s,n,date '2026-04-01' + n,'V','S','M' FROM generate_series(%s::int,%s::int) n
               RETURNING submission_id""", (PROJECT_ID, start, end)
        ).fetchall()[-1]["submission_id"]


def edit_file(content, fields):
    book = load_workbook(BytesIO(content))
    for ref, value in fields.items():
        book.active[ref] = value
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_verified_export_checks_history_for_unidentified_rows(database, client):
    setup(client)
    sid = add_sends(3, 10)
    before = history()
    base = client.get(f"/api/submissions/{sid}/xlsx").content
    file = edit_file(base, {"AW32": None, "C32": "RENUMBERED", "A38": "Added", "C38": "123"})
    info = upload(client, file).json()
    assert info["verified"]
    assert [(d["excel_row"], d["auto_new"]) for d in info["changes"]] == [(32, False), (38, True)]
    assert info["changes"][0]["matched_by_history"] and not info["missing"]
    assert upload(client, file, info).json() == {"count": 3, "removed": 0}
    assert history() == before


def test_regular_submission_export_is_its_own_baseline(database, client):
    setup(client)
    sid = add_sends(3, 10)
    before = history()
    exported = client.get(f"/api/submissions/{sid}/xlsx")
    assert "_Planliste_010.xlsx" in exported.headers["content-disposition"]
    preview = upload(client, exported.content).json()
    assert preview["verified"] and preview["file_number"] == preview["latest"] == 10
    assert not preview["changes"] and not preview["warnings"]
    payload = edit_file(exported.content, {"C32": "B", "A32": "Other name", "G32": "z", "P15": "F"})
    info = upload(client, payload).json()
    assert len(info["changes"]) == 1 and not info["missing"]
    assert info["changes"][0]["previous"]["drawing_code"] == "CODE-1"
    assert upload(client, payload, info).status_code == 200
    assert history() == before
    # Reusing the saved Excel must not undo subsequent app changes to untouched fields.
    next_file = edit_file(exported.content, {"A35": "New second title"})
    review = upload(client, next_file).json()
    assert len(review["changes"]) == 1 and review["changes"][0]["drawing_code"] == "CODE-2"
    assert upload(client, next_file, review).status_code == 200
    out = read_planliste(client.get(f"/api/submissions/{sid}/xlsx").content)
    assert [(d.drawing_code, d.drawing_name) for d in out.drawings] == [("B", "Other name"), ("CODE-2", "New second title")]
    assert out.sends[0].items[0].revision_index == "0"
    assert out.sends[-1].status == "V"


def test_changed_in_both_places_and_newer_submission(database, client):
    setup(client)
    sid = add_sends(3, 10)
    base = client.get(f"/api/submissions/{sid}/xlsx").content
    file = edit_file(base, {"A32": "Excel"})
    with connect() as conn:
        conn.execute("UPDATE drawings SET drawing_name='App' WHERE drawing_code='CODE-1'")
    info = upload(client, file).json()
    assert info["warnings"] and upload(client, file, info).status_code == 409
    assert upload(client, file, info, accept=True).status_code == 200
    preview = upload(client, file).json()
    add_sends(11, 11)
    assert upload(client, file, preview).status_code == 409
    stale = upload(client, file)
    assert stale.status_code == 409 and "#11" in stale.json()["detail"]


def test_legacy_export_matches_unique_history_without_prompt(database, client):
    setup(client)
    before = history()
    file = planliste_bytes({"C32": "1_R_021_5_P_300_0070", "A32": "Revised", "G32": "00"})
    info = upload(client, file).json()
    change, = info["changes"]
    assert change["previous"]["drawing_code"] == "CODE-1"
    assert change["matched_by_history"] and not change["auto_new"] and not info["missing"]
    assert upload(client, file, info, {32: None}).status_code == 422
    assert upload(client, file, info).json() == {"count": 2, "removed": 0}
    assert history() == before
    sheet = load_workbook(BytesIO(client.get(URL + "/planliste.xlsx").content)).active
    assert (sheet["C32"].value, sheet["A32"].value, sheet["G32"].value) == ("1_R_021_5_P_300_0070", "Revised", 0)


def test_identical_histories_require_one_to_one_matching(database, client):
    setup(client)
    with connect() as conn:
        conn.execute("""INSERT INTO submission_items (submission_id,drawing_id,revision_index)
                        SELECT s.submission_id,d.drawing_id,'0' FROM submissions s JOIN drawings d USING(project_id)
                        WHERE s.versand_nr=1 AND d.drawing_code='CODE-2'""")
    before = history()
    file = planliste_bytes({"C32": "A", "C35": "B", "G35": 0})
    info = upload(client, file).json()
    a, b = [d["id"] for d in info["missing"]]
    assert all(not d["auto_new"] and not d["previous"] for d in info["changes"])
    assert upload(client, file, info).status_code == 422
    assert upload(client, file, info, {32: a, 35: a}).status_code == 422
    assert upload(client, file, info, {32: b, 35: a}).status_code == 200
    assert history() == before


def test_extra_row_with_copied_submission_is_not_new(database, client):
    setup(client)
    file = planliste_bytes({"A38": "Copy", "C38": "COPY", "G38": 0})
    info = upload(client, file).json()
    assert not info["missing"] and not info["changes"][0]["auto_new"]
    assert upload(client, file, info).status_code == 422
    assert upload(client, file, info, {38: None}).status_code == 422


def test_changed_history_invalidates_automatic_match(database, client):
    setup(client)
    file = planliste_bytes({"C32": "CHANGED"})
    info = upload(client, file).json()
    assert info["changes"][0]["matched_by_history"]
    with connect() as conn:
        conn.execute("UPDATE submission_items SET revision_index='a'")
    assert upload(client, file, info).status_code == 409
