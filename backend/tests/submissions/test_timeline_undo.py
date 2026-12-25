from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from planliste_factory import PROJECT_ID, planliste_bytes
from app.core.db import connect
from app.submissions.undo import undo


def state():
    with connect() as conn:
        return [conn.execute(f"SELECT * FROM {table} ORDER BY 1,2").fetchall()
                for table in ("submissions", "submission_items", "collecting_hours_files")]


@pytest.fixture
def original(database, client):
    response = client.post("/api/projects/import/confirm", files={"file": ("base.xlsx", planliste_bytes())})
    assert response.status_code == 201
    with connect() as conn:
        conn.execute("UPDATE submissions SET subject='Test', overtime=true, overtime_hours=38 WHERE versand_nr=1")
        conn.execute("""INSERT INTO collecting_hours_files (submission_id, file_extension, original_name)
                        SELECT submission_id,'xlsx','hours.xlsx' FROM submissions WHERE versand_nr=1""")
    return state()


def test_shift_same_project_preserves_spacing_and_order(original, client):
    items = [dict(project_id=r["project_id"], submission_id=r["submission_id"],
                  submission_date=str(r["submission_date"])) for r in reversed(original[0])]
    token = str(uuid4())
    response = client.patch("/api/timeline/shift", json=dict(days=-2, items=items),
                            headers={"X-Timeline-Action": token})
    assert response.status_code == 200, response.text
    moved = state()
    for row in moved[0]:
        row["submission_date"] += timedelta(days=2)
    assert moved == original
    assert client.post("/api/timeline/undo/" + token).status_code == 204
    assert state() == original


def test_shift_across_projects_is_atomic_and_undoable(original, client):
    other = planliste_bytes({"B2": "Z_OTHER"})
    assert client.post("/api/projects/import/confirm", files={"file": ("other.xlsx", other)}).status_code == 201
    initial = state()
    items = [dict(project_id=r["project_id"], submission_id=r["submission_id"],
                  submission_date=str(r["submission_date"])) for r in initial[0] if r["versand_nr"] == 1]
    path = "/api/timeline/shift"
    assert client.patch(path, json=dict(days=9, items=items * 2)).status_code == 422
    stale = [items[0], {**items[1], "submission_date": "2027-01-01"}]
    assert client.patch(path, json=dict(days=9, items=stale)).status_code == 409
    assert state() == initial
    tokens = []
    for days in [30, -3]:
        tokens.append(str(uuid4()))
        response = client.patch(path, json=dict(days=days, items=items), headers={"X-Timeline-Action": tokens[-1]})
        assert response.status_code == 200, response.text
        assert all(row["versand_nr"] == 2 for row in response.json())
        items = [{k: row[k] for k in items[0]} for row in response.json()]
    for old, new in zip(initial[0], state()[0]):
        assert new["submission_date"] == old["submission_date"] + timedelta(days=27 if old["versand_nr"] == 1 else 0)
    for token in reversed(tokens):
        assert client.post("/api/timeline/undo/" + token).status_code == 204
    assert state() == initial


@pytest.mark.parametrize("op", ["move", "resize", "delete", "duplicate", "edit", "create"])
def test_each_undo_restores_exact_submission(original, client, op):
    token = str(uuid4())
    headers = {"X-Timeline-Action": token}
    path = "/api/submissions/" + str(original[0][0]["submission_id"])
    data = dict(submission_date="2026-05-14", subject="Another", status="F", drawing_ids=[original[1][0]["drawing_id"]])
    if op == "move":
        response = client.patch(path + "/date", headers=headers, json={"submission_date": "2027-01-01"})
    elif op == "resize":
        response = client.patch(path + "/duration", headers=headers, json={"duration_days": 24, "anchor": "start"})
    elif op == "delete":
        response = client.delete(path, headers=headers)
    elif op == "duplicate":
        response = client.post(path + "/duplicate", headers=headers)
    elif op == "edit":
        response = client.patch(path, headers=headers, json=dict(data, revised_ids=data["drawing_ids"]))
    else:
        response = client.post(f"/api/projects/{PROJECT_ID}/submissions", headers=headers, json=dict(data, format="S", channel="M"))
    assert response.is_success, response.text
    assert state() != original
    assert client.post("/api/timeline/undo/" + token).status_code == 204
    assert state() == original
    assert client.post("/api/timeline/undo/" + token).status_code == 409


def test_latest_action_only_and_conflicts(original, client):
    path = "/api/submissions/" + str(original[0][0]["submission_id"])
    first, second = str(uuid4()), str(uuid4())
    for key in [first, second]:
        assert client.post(path + "/duplicate", headers={"X-Timeline-Action": key}).is_success
    assert client.post("/api/timeline/undo/" + first).status_code == 409
    with connect() as conn, pytest.raises(HTTPException) as exc:
        undo(conn, uuid4(), UUID(second))
    assert exc.value.status_code == 409
    assert client.patch(path + "/date", json={"submission_date": "2027-02-14"}).is_success
    current = state()
    assert client.post("/api/timeline/undo/" + second).status_code == 409
    assert state() == current


def test_successive_undo_restores_each_previous_state(original, client):
    path = "/api/submissions/" + str(original[0][0]["submission_id"])
    steps = []
    for method, suffix, data in [
        ("PATCH", "/date", {"submission_date": "2027-01-01"}),
        ("PATCH", "/duration", {"duration_days": 12, "anchor": "end"}),
        ("POST", "/duplicate", None),
        ("DELETE", "", None),
    ]:
        token = str(uuid4())
        steps.append((token, state()))
        response = client.request(method, path + suffix, headers={"X-Timeline-Action": token}, json=data)
        assert response.is_success, response.text
    for token, expected in reversed(steps):
        response = client.post("/api/timeline/undo/" + token)
        assert response.status_code == 204, response.text
        assert state() == expected
    assert client.post("/api/timeline/undo/" + token).status_code == 409


def test_do_not_undo_over_intervening_change(original, client):
    path = "/api/submissions/" + str(original[0][0]["submission_id"])
    first, second = str(uuid4()), str(uuid4())
    assert client.post(path + "/duplicate", headers={"X-Timeline-Action": first}).is_success
    assert client.patch(path + "/date", json={"submission_date": "2027-01-01"}).is_success
    saved = state()
    assert client.delete(path, headers={"X-Timeline-Action": second}).is_success
    assert client.post("/api/timeline/undo/" + second).status_code == 204
    assert client.post("/api/timeline/undo/" + first).status_code == 409
    assert state() == saved
