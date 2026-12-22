"""API dự án và lần gửi (task 04).

Dữ liệu được chèn thẳng bằng SQL, không phụ thuộc phần nạp file Excel.
"""

import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import psycopg
import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.core.db import connect
from app.main import app

PROJECT = "P26_TEST_A"
OTHER = "P26_TEST_B"


@pytest.fixture
def conn(database: str) -> Iterator[psycopg.Connection]:
    with connect(autocommit=True) as conn:
        yield conn


@pytest.fixture
def drawings(conn: psycopg.Connection) -> list[int]:
    """Dự án PROJECT với 3 bản vẽ (thứ tự chèn khác thứ tự mã), chưa gửi lần nào."""
    add_project(conn, PROJECT, "Dự án A")
    first = add_drawing(conn, PROJECT, "CODE-9", "R(021)01.1")
    second = add_drawing(conn, PROJECT, "CODE-2", "R(021)01.1")
    third = add_drawing(conn, PROJECT, "CODE-3", "R(021)01.2")
    return [first, second, third]


def add_project(conn: psycopg.Connection, project_id: str, name: str | None = None) -> None:
    conn.execute(
        "INSERT INTO projects (project_id, project_name) VALUES (%s, %s)",
        (project_id, name),
    )


def add_drawing(conn: psycopg.Connection, project_id: str, code: str, section: str | None = None) -> int:
    return conn.execute(
        "INSERT INTO drawings (project_id, drawing_code, drawing_name, section)"
        " VALUES (%s, %s, %s, %s) RETURNING drawing_id",
        (project_id, code, f"Tên {code}", section),
    ).fetchone()["drawing_id"]


def add_history(
    conn: psycopg.Connection,
    project_id: str,
    versand_nr: int,
    items: dict[int, str],
    date: str = "2026-03-06",
) -> int:
    """Một lần gửi có sẵn, như dữ liệu nạp từ file Excel."""
    submission_id = conn.execute(
        "INSERT INTO submissions (project_id, versand_nr, submission_date, status, format, channel)"
        " VALUES (%s, %s, %s, 'P', 'H', 'W') RETURNING submission_id",
        (project_id, versand_nr, date),
    ).fetchone()["submission_id"]
    for drawing_id, index in items.items():
        conn.execute(
            "INSERT INTO submission_items (submission_id, drawing_id, revision_index) VALUES (%s, %s, %s)",
            (submission_id, drawing_id, index),
        )
    return submission_id


def count(conn: psycopg.Connection, table: str) -> int:
    return conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]


def body(drawing_ids: list[int], **values: object) -> dict:
    return {
        "submission_date": "2026-12-12",
        "status": "V",
        "format": "S",
        "channel": "M",
        "drawing_ids": drawing_ids,
    } | values


def create(client: TestClient, drawing_ids: list[int], project_id: str = PROJECT, **values: object) -> dict:
    response = client.post(f"/api/projects/{project_id}/submissions", json=body(drawing_ids, **values))
    assert response.status_code == 201, response.text
    return response.json()


def indexes(submission: dict) -> dict[str, str]:
    return {d["drawing_code"]: d["revision_index"] for d in submission["drawings"]}


def preview(client: TestClient, drawing_ids: list[int], project_id: str = PROJECT):
    return client.get(f"/api/projects/{project_id}/drawings/next-index", params={"drawing_ids": drawing_ids})


def test_done_uses_next_slot_and_undo_restores_order(client, conn, drawings):
    today = datetime.now(timezone.utc).date()
    past = (today - timedelta(days=1)).isoformat()
    future = (today + timedelta(days=1)).isoformat()
    add_history(conn, PROJECT, 47, {drawings[0]: "0"}, past)
    a, b, c = [
        add_history(conn, PROJECT, nr, {drawing: "a"}, today.isoformat())
        for nr, drawing in enumerate(drawings, 48)
    ]
    add_history(conn, PROJECT, 51, {drawings[0]: "b"}, future)
    add_project(conn, OTHER)
    other = add_history(conn, OTHER, 48, {}, today.isoformat())

    def done(sid, expected, sent, token):
        return client.post(
            f"/api/submissions/{sid}/done", headers={"X-Timeline-Action": token},
            json={"utc_offset_minutes": 0, "expected_ids": expected, "done_ids": sent},
        )

    def order():
        return [(s["submission_id"], s["versand_nr"]) for s in
                client.get(f"/api/projects/{PROJECT}/submissions").json()]

    before = order()
    first, second = str(uuid4()), str(uuid4())
    result = done(b, [a, b, c], [], first)
    assert result.status_code == 200, result.text
    assert [(s["submission_id"], s["versand_nr"]) for s in result.json()] == [(b, 48), (a, 49), (c, 50)]
    assert order() == [before[0], (b, 48), (a, 49), (c, 50), before[-1]]
    assert indexes(client.get(f"/api/submissions/{b}").json()) == {"CODE-2": "a"}
    assert client.get(f"/api/submissions/{other}").json()["versand_nr"] == 48
    assert done(c, [a, b, c], [], str(uuid4())).status_code == 409
    assert done(c, [b, a, c], [other], str(uuid4())).status_code == 422
    assert done(before[-1][0], [b, a, c], [], str(uuid4())).status_code == 409
    assert done(c, [b, a, c], [b], second).status_code == 200
    assert order()[1:4] == [(b, 48), (c, 49), (a, 50)]
    assert client.post("/api/timeline/undo/" + second).status_code == 204
    assert order()[1:4] == [(b, 48), (a, 49), (c, 50)]
    assert client.post("/api/timeline/undo/" + first).status_code == 204
    assert order() == before


def test_done_order_survives_later_changes(client, conn, drawings):
    today = datetime.now(timezone.utc).date().isoformat()
    a, b, c = [add_history(conn, PROJECT, nr, {drawing: "0"}, today) for nr, drawing in enumerate(drawings, 1)]
    result = client.post(f"/api/submissions/{c}/done",
                         json={"utc_offset_minutes": 0, "expected_ids": [a, b, c], "done_ids": []})
    assert result.status_code == 200
    assert client.patch(f"/api/submissions/{c}/duration", json={"duration_days": 3, "anchor": "end"}).is_success
    duplicate = client.post(f"/api/submissions/{c}/duplicate").json()
    assert [s["submission_id"] for s in client.get(f"/api/projects/{PROJECT}/submissions").json()] == [
        c, a, b, duplicate["submission_id"],
    ]


def test_index_changes_only_when_revised(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first, second, _ = drawings

    one = create(client, [first])
    two = create(client, [first, second])
    three = create(client, [second, first], revised_ids=[first])
    four = create(client, [first, second], revised_ids=[second, first])
    five = create(client, [first, second])

    assert [s["versand_nr"] for s in (one, two, three, four, five)] == [1, 2, 3, 4, 5]
    assert indexes(one) == {"CODE-9": "0"}
    assert indexes(two) == {"CODE-9": "0", "CODE-2": "0"}
    assert indexes(three) == {"CODE-9": "a", "CODE-2": "0"}
    assert indexes(four) == {"CODE-9": "b", "CODE-2": "a"}
    assert indexes(five) == {"CODE-9": "b", "CODE-2": "a"}


def test_never_sent_gets_zero_even_if_revised(client: TestClient, drawings: list[int]) -> None:
    created = create(client, drawings[:1], revised_ids=drawings[:1])
    assert indexes(created) == {"CODE-9": "0"}


def test_update_item_index(client: TestClient, drawings: list[int]) -> None:
    first, second, third = drawings
    created = create(client, [first, second])

    response = client.patch(
        f"/api/submissions/{created['submission_id']}/items/{first}",
        json={"revision_index": "C"},
    )

    assert response.status_code == 200, response.text
    # Chữ hoa được đưa về chữ thường, đúng quy tắc index
    assert response.json() == {
        "submission_id": created["submission_id"],
        "drawing_id": first,
        "revision_index": "c",
    }
    detail = client.get(f"/api/submissions/{created['submission_id']}").json()
    assert indexes(detail) == {"CODE-9": "c", "CODE-2": "0"}
    project = client.get(f"/api/projects/{PROJECT}").json()
    current = {drawing["drawing_code"]: drawing["current_index"] for drawing in project["drawings"]}
    assert current["CODE-9"] == "c"

    for invalid in ("01", "A1", "", "0a", "ä"):
        response = client.patch(
            f"/api/submissions/{created['submission_id']}/items/{first}",
            json={"revision_index": invalid},
        )
        assert response.status_code == 422, invalid

    response = client.patch(
        f"/api/submissions/{created['submission_id']}/items/{third}",
        json={"revision_index": "0"},
    )
    assert response.status_code == 404


def test_revised_ids_must_be_sent(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first, second, _ = drawings
    response = client.post(f"/api/projects/{PROJECT}/submissions", json=body([first], revised_ids=[second]))
    assert response.status_code == 422, response.text
    assert count(conn, "submissions") == 0


def test_create_returns_and_stores_the_submission(
    client: TestClient, conn: psycopg.Connection, drawings: list[int]
) -> None:
    first, second, third = drawings

    created = create(client, [third, first], status="F", format="H", channel="P")

    assert created == client.get(f"/api/submissions/{created['submission_id']}").json()
    assert {k: created[k] for k in created if k not in ("submission_id", "drawings")} == {
        "project_id": PROJECT,
        "project_name": "Dự án A",
        "versand_nr": 1,
        "submission_date": "2026-12-12",
        "duration_days": 1,
        "subject": "",
        "note": "",
        "status": "F",
        "format": "H",
        "channel": "P",
        "additional_cost": False,
        "extra_charge_id": None,
        "overtime": False,
        "overtime_hours": None,
        "team_id": None,
        "team_ids": [],
        "team_names": {},
        "drawing_teams": {},
        "team_name": None,
        "has_collecting_hours": False,
        "drawing_count": 2,
    }
    # Theo thứ tự nạp, không theo thứ tự gửi lên
    assert created["drawings"][0] == {
        "drawing_id": first,
        "drawing_code": "CODE-9",
        "drawing_name": "Tên CODE-9",
        "section": "R(021)01.1",
        "revision_index": "0",
    }
    assert [d["drawing_id"] for d in created["drawings"]] == [first, third]
    stored = conn.execute(
        "SELECT DISTINCT d.project_id FROM submission_items i JOIN drawings d USING (drawing_id)"
    ).fetchall()
    assert stored == [{"project_id": PROJECT}]


def test_shared_submission_teams(client, conn, drawings):
    a, b = [row["team_id"] for row in conn.execute("SELECT team_id FROM teams ORDER BY team_id LIMIT 2")]
    owners = {str(d): a if i == 0 else b for i, d in enumerate(drawings)}
    created = create(client, drawings, team_ids=[b, a], drawing_teams=owners, overtime=True, overtime_hours=3)
    path = f"/api/submissions/{created['submission_id']}"
    assert created["team_ids"] == [a, b]
    assert created["team_name"] == "Team 1 · Team 2"
    assert created["drawing_teams"] == owners
    assert client.get("/api/submissions").json()[0]["team_ids"] == [a, b]
    stats = client.get(f"/api/projects/{PROJECT}/dashboard").json()
    assert stats["ot_hours"] == 3
    assert [(t["team_id"], t["drawing_count"], t["submission_count"]) for t in stats["teams"]] == [
        (a, 1, 1), (b, 2, 1)
    ]
    duplicate = client.post(path + "/duplicate").json()
    assert duplicate["drawing_teams"] == owners and duplicate["team_ids"] == [a, b]
    assert duplicate["overtime"] is False
    token = str(uuid4())
    response = client.patch(path, headers={"X-Timeline-Action": token}, json={"note": "Updated", "team_ids": [b]})
    assert response.json()["team_ids"] == [b] and response.json()["drawing_teams"] == {}
    assert client.post("/api/timeline/undo/" + token).status_code == 204
    assert client.get(path).json() == created


def test_shared_submission_without_per_drawing_teams(client, conn, drawings):
    a, b = [row["team_id"] for row in conn.execute("SELECT team_id FROM teams ORDER BY team_id LIMIT 2")]
    created = create(client, drawings, team_ids=[b, a])
    assert created["team_ids"] == [a, b]
    assert created["drawing_teams"] == {}
    path = f"/api/submissions/{created['submission_id']}"
    updated = client.patch(path, json={
        "submission_date": created["submission_date"], "subject": "", "status": created["status"],
        "team_ids": [b], "drawing_ids": drawings,
    })
    assert updated.status_code == 200
    assert updated.json()["team_ids"] == [b] and updated.json()["drawing_teams"] == {}


def test_assign_teams_to_imported_drawings(client, conn, drawings):
    a, b = [row["team_id"] for row in conn.execute("SELECT team_id FROM teams ORDER BY team_id LIMIT 2")]
    first, second, other = drawings
    sid = add_history(conn, PROJECT, 1, {first: "c", second: "7"})
    path = f"/api/submissions/{sid}"
    for invalid in ({first: a, second: b, other: b}, {first: a, second: 99999}):
        assert client.patch(path, json={"note": "", "team_ids": [a, b], "drawing_teams": invalid}).status_code == 422
    assert client.get(path).json()["team_ids"] == []
    owners = {str(first): b, str(second): a}
    updated = client.patch(path, json={"note": "", "team_ids": [a, b], "drawing_teams": owners}).json()
    assert updated["drawing_teams"] == owners
    assert [d["revision_index"] for d in updated["drawings"]] == ["c", "7"]
    assert client.patch(path, json={"note": "ok"}).json()["drawing_teams"] == owners
    assert client.patch(path, json={"note": "ok", "team_ids": []}).json()["team_ids"] == []


def test_submission_note(client, conn, drawings):
    note = "Chờ xác nhận 21/12\nKiểm tra bản vẽ A/B"
    created = create(client, drawings[:1], note=note)
    assert created["note"] == note
    sid = created["submission_id"]
    path = f"/api/submissions/{sid}"
    conn.execute("UPDATE submission_items SET revision_index='c' WHERE submission_id=%s", (sid,))
    before = client.get(path).json()
    after = client.patch(path, json={"note": "Đã xác nhận"}).json()
    assert after == {**before, "note": "Đã xác nhận"}
    assert client.get(path).json() == after
    assert client.post(path + "/duplicate").json()["note"] == after["note"]
    edit = dict(submission_date=created["submission_date"], status="F", drawing_ids=drawings)
    assert client.patch(path, json=edit).json()["note"] == after["note"]
    assert client.patch(path, json=dict(edit, note=note)).json()["note"] == note
    assert client.patch(path, json={"note": ""}).json()["note"] == ""
    assert client.get(path).json()["note"] == ""


def test_update_submission_duration(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    created = create(client, drawings[:1])
    url = f"/api/submissions/{created['submission_id']}/duration"

    response = client.patch(url, json={"duration_days": 3})

    assert response.status_code == 200, response.text
    assert response.json()["duration_days"] == 3
    assert client.get(f"/api/submissions/{created['submission_id']}").json()["duration_days"] == 3
    assert conn.execute(
        "SELECT duration_days FROM submissions WHERE submission_id = %s",
        (created["submission_id"],),
    ).fetchone() == {"duration_days": 3}


@pytest.mark.parametrize("duration", [0, 366, 1.5])
def test_update_submission_duration_validation(
    client: TestClient, drawings: list[int], duration: int | float
) -> None:
    created = create(client, drawings[:1])
    response = client.patch(
        f"/api/submissions/{created['submission_id']}/duration",
        json={"duration_days": duration},
    )
    assert response.status_code == 422


def test_update_missing_submission_duration(client: TestClient, conn: psycopg.Connection) -> None:
    response = client.patch("/api/submissions/999999/duration", json={"duration_days": 2})
    assert response.status_code == 404


def test_continues_imported_history(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    """Như file mẫu: đã có 41 lần gửi, bản vẽ đang ở index `c`."""
    first, second, _ = drawings
    history = {1: "0", 10: "a", 20: "b", 30: "c"}
    for nr in range(1, 42):
        add_history(conn, PROJECT, nr, {first: history[nr]} if nr in history else {})

    unchanged = create(client, [first, second])
    revised = create(client, [first], revised_ids=[first])

    assert unchanged["versand_nr"] == 42
    assert indexes(unchanged) == {"CODE-9": "c", "CODE-2": "0"}
    assert indexes(revised) == {"CODE-9": "d"}


def test_latest_index_follows_versand_nr(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    """Lần gửi 2 được ghi sau lần 3 và có ngày muộn hơn: index gần nhất vẫn là của lần 3."""
    first = drawings[0]
    add_history(conn, PROJECT, 3, {first: "b"}, date="2026-01-01")
    add_history(conn, PROJECT, 2, {first: "a"}, date="2026-06-01")

    created = create(client, [first], revised_ids=[first])

    # Tạo xong thì cả dự án được đánh số lại theo ngày gửi
    assert created["versand_nr"] == 3
    assert indexes(created) == {"CODE-9": "c"}


def test_date_earlier_than_previous_send_is_allowed(client: TestClient, drawings: list[int]) -> None:
    later = create(client, drawings[:1], submission_date="2026-12-12")
    earlier = create(client, drawings[:1], submission_date="2026-01-05")
    assert earlier["versand_nr"] == 1
    assert indexes(earlier) == {"CODE-9": "0"}
    assert client.get(f"/api/submissions/{later['submission_id']}").json()["versand_nr"] == 2


def test_versand_nr_is_per_project(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    add_project(conn, OTHER)
    other = add_drawing(conn, OTHER, "CODE-9")
    add_history(conn, OTHER, 41, {other: "c"})

    assert create(client, drawings[:1])["versand_nr"] == 1
    # Mỗi dự án đánh số riêng theo ngày gửi: số 41 nạp sẵn thành 1
    assert create(client, [other], project_id=OTHER)["versand_nr"] == 2


def test_preview_next_index(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first, second, _ = drawings
    add_history(conn, PROJECT, 5, {first: "c"})

    response = preview(client, [second, first])

    assert response.status_code == 200
    assert response.json() == {
        "project_id": PROJECT,
        "next_versand_nr": 6,
        "drawings": [
            {"drawing_id": first, "drawing_code": "CODE-9", "current_index": "c", "next_index": "d"},
            {"drawing_id": second, "drawing_code": "CODE-2", "current_index": None, "next_index": "0"},
        ],
    }
    assert count(conn, "submissions") == 1


def test_no_revision_past_z(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first, second, _ = drawings
    add_history(conn, PROJECT, 1, {first: "z"})

    shown = preview(client, [first, second]).json()["drawings"]
    assert [(d["current_index"], d["next_index"]) for d in shown] == [("z", None), (None, "0")]

    url = f"/api/projects/{PROJECT}/submissions"
    response = client.post(url, json=body([second, first], revised_ids=[first]))
    assert response.status_code == 409
    assert response.json() == {"detail": "No index left after 'z' for drawings: CODE-9 (currently 'z')."}
    # Không ghi gì, kể cả cho bản vẽ còn hợp lệ
    assert (count(conn, "submissions"), count(conn, "submission_items")) == (1, 1)

    # Gửi lại mà không sửa thì vẫn được
    assert indexes(create(client, [first])) == {"CODE-9": "z"}


@pytest.mark.parametrize(
    "invalid",
    [
        {"drawing_ids": []},
        {"drawing_ids": [0]},
        {"drawing_ids": [2**63]},
        {"status": "X"},
        {"format": "X"},
        {"channel": "X"},
        {"submission_date": "2026-02-30"},
        {"submission_date": "1999-12-31"},
        {"submission_date": "2100-01-01"},
        {"versand_nr": 7},
        {"revised_ids": [999]},
        {"revised_ids": None},
    ],
)
def test_invalid_body(client: TestClient, conn: psycopg.Connection, drawings: list[int], invalid: dict) -> None:
    response = client.post(f"/api/projects/{PROJECT}/submissions", json=body(drawings) | invalid)
    assert response.status_code == 422, response.text
    assert count(conn, "submissions") == 0


@pytest.mark.parametrize("field", ["submission_date", "status", "format", "channel", "drawing_ids"])
def test_required_fields(client: TestClient, conn: psycopg.Connection, drawings: list[int], field: str) -> None:
    data = body(drawings)
    del data[field]
    response = client.post(f"/api/projects/{PROJECT}/submissions", json=data)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert count(conn, "submissions") == 0


def test_duplicate_and_foreign_drawings(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    add_project(conn, OTHER)
    other = add_drawing(conn, OTHER, "CODE-9")
    url = f"/api/projects/{PROJECT}/submissions"

    assert client.post(url, json=body([drawings[0], drawings[0]])).status_code == 422
    for response in (client.post(url, json=body([drawings[0], other])), preview(client, [drawings[0], other])):
        assert response.status_code == 422
        assert response.json() == {"detail": f"Drawings not in project {PROJECT}: id {other}."}
    assert count(conn, "submissions") == 0


def test_not_found(client: TestClient, drawings: list[int]) -> None:
    for response in (
        client.get("/api/projects/NOPE"),
        client.get("/api/projects/NOPE/submissions"),
        client.post("/api/projects/NOPE/submissions", json=body(drawings)),
        preview(client, drawings, project_id="NOPE"),
        client.get("/api/submissions/999"),
    ):
        assert response.status_code == 404, response.url
        assert isinstance(response.json()["detail"], str)


def test_projects(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first = drawings[0]
    add_project(conn, OTHER)
    add_history(conn, PROJECT, 1, {first: "0"}, date="2026-06-01")
    last = add_history(conn, PROJECT, 2, {first: "a"}, date="2026-03-01")

    listed = client.get("/api/projects").json()
    detail = client.get(f"/api/projects/{PROJECT}").json()

    assert [p["project_id"] for p in listed] == [PROJECT, OTHER]
    assert (listed[0]["drawing_count"], listed[0]["submission_count"]) == (3, 2)
    assert listed[0]["last_submission"] == {
        "submission_id": last,
        "versand_nr": 2,
        "submission_date": "2026-03-01",
        "status": "P",
    }
    assert (listed[1]["drawing_count"], listed[1]["submission_count"], listed[1]["last_submission"]) == (0, 0, None)
    assert detail["has_original_planliste"] is False
    assert {k: v for k, v in detail.items() if k not in ("drawings", "sections", "has_original_planliste")} == listed[0]
    assert detail["sections"] == []
    assert [(d["drawing_code"], d["section"], d["current_index"], d["last_versand_nr"]) for d in detail["drawings"]] == [
        ("CODE-9", "R(021)01.1", "a", 2),
        ("CODE-2", "R(021)01.1", None, None),
        ("CODE-3", "R(021)01.2", None, None),
    ]


def test_submission_lists(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first, second, _ = drawings
    add_project(conn, OTHER, "Dự án B")
    other = add_drawing(conn, OTHER, "CODE-9")
    add_history(conn, PROJECT, 1, {first: "0", second: "0"}, date="2026-03-06")
    add_history(conn, PROJECT, 2, {first: "a"}, date="2026-01-15")
    add_history(conn, OTHER, 1, {other: "0"}, date="2026-02-01")

    def listed(url: str, **params: object) -> list[tuple]:
        response = client.get(url, params=params)
        assert response.status_code == 200, response.text
        return [(s["project_id"], s["versand_nr"], s["drawing_count"]) for s in response.json()]

    a1, a2, b1 = (PROJECT, 1, 2), (PROJECT, 2, 1), (OTHER, 1, 1)
    assert listed("/api/submissions") == [a2, b1, a1]
    assert listed("/api/submissions", **{"from": "2026-02-01", "to": "2026-03-06"}) == [b1, a1]
    assert listed("/api/submissions", to="2026-02-01") == [a2, b1]
    assert listed("/api/submissions", project_id=OTHER) == [b1]
    assert listed("/api/submissions", project_id=[OTHER, PROJECT], **{"from": "2026-03-01"}) == [a1]
    assert listed("/api/submissions", project_id="NOPE") == []
    assert listed(f"/api/projects/{PROJECT}/submissions") == [a1, a2]
    assert client.get("/api/submissions", params={"from": "2026-02-02", "to": "2026-02-01"}).status_code == 422
    assert client.get("/api/submissions", params={"from": "hôm qua"}).status_code == 422


@pytest.fixture
def server(database: str, as_owner: None) -> Iterator[str]:
    """Uvicorn thật, để nhiều request chạy đồng thời như khi dùng app."""
    server = uvicorn.Server(uvicorn.Config(app, port=0, lifespan="off", log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline, "uvicorn không khởi động được"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def post(url: str, data: dict) -> tuple[int, dict]:
    request = urllib.request.Request(url, json.dumps(data).encode(), {
        "Content-Type": "application/json", "X-Workspace-Request": "1",
    })
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def post_together(conn: psycopg.Connection, url: str, bodies: list[dict], waiting: int) -> list[tuple[int, dict]]:
    """Giữ khoá dự án cho tới khi `waiting` request cùng đang chờ, rồi mới thả: chắc chắn chúng chạy chồng nhau."""
    with ThreadPoolExecutor(len(bodies)) as pool:
        with connect() as holder:
            holder.execute("SELECT 1 FROM projects WHERE project_id = %s FOR UPDATE", (PROJECT,))
            futures = [pool.submit(post, url, data) for data in bodies]
            deadline = time.monotonic() + 30
            while True:
                blocked = conn.execute(
                    "SELECT count(*) AS n FROM pg_stat_activity"
                    " WHERE datname = current_database() AND wait_event_type = 'Lock'"
                ).fetchone()["n"]
                if blocked >= waiting:
                    break
                assert time.monotonic() < deadline, f"chỉ có {blocked}/{waiting} request đang chờ khoá"
                time.sleep(0.02)
        return [future.result() for future in futures]


def test_concurrent_creates(conn: psycopg.Connection, drawings: list[int], server: str) -> None:
    url = f"{server}/api/projects/{PROJECT}/submissions"

    # Mỗi lần đều đánh dấu đã sửa: index phải tăng lần lượt, không trùng
    requests = [body(drawings[:1], revised_ids=drawings[:1]) for _ in range(10)]
    results = post_together(conn, url, requests, waiting=10)

    assert [status for status, _ in results] == [201] * 10
    sent = sorted((s["versand_nr"], s["drawings"][0]["revision_index"]) for _, s in results)
    assert sent == list(zip(range(1, 11), "0abcdefghi"))


def test_more_concurrent_creates_than_server_threads(
    conn: psycopg.Connection, drawings: list[int], server: str
) -> None:
    """Endpoint đồng bộ chạy trên 40 thread; request giữ khoá không được kẹt vì các request đang chờ."""
    url = f"{server}/api/projects/{PROJECT}/submissions"

    results = post_together(conn, url, [body(drawings[:2]) for _ in range(27)] + [body(drawings[2:])] * 27, waiting=40)

    assert [status for status, _ in results] == [201] * 54
    assert sorted(s["versand_nr"] for _, s in results) == list(range(1, 55))


def test_project_items_are_the_cells_of_its_sheet(
    client: TestClient, conn: psycopg.Connection, drawings: list[int]
) -> None:
    first, second, _ = drawings
    add_project(conn, OTHER)
    add_history(conn, OTHER, 1, {add_drawing(conn, OTHER, "CODE-9"): "0"})
    one = add_history(conn, PROJECT, 1, {first: "0"})
    two = add_history(conn, PROJECT, 2, {first: "a", second: "0"})

    response = client.get(f"/api/projects/{PROJECT}/submission-items")

    assert response.json() == [
        {"submission_id": one, "drawing_id": first, "revision_index": "0"},
        {"submission_id": two, "drawing_id": first, "revision_index": "a"},
        {"submission_id": two, "drawing_id": second, "revision_index": "0"},
    ]
    assert client.get("/api/projects/UNKNOWN/submission-items").status_code == 404


def test_delete_latest_submission(client: TestClient, conn: psycopg.Connection, drawings: list[int]) -> None:
    first, second, _ = drawings
    create(client, [first])
    latest = create(client, [first, second], revised_ids=[first])

    response = client.delete(f"/api/submissions/{latest['submission_id']}")

    assert response.status_code == 204, response.text
    assert count(conn, "submissions") == 1
    assert count(conn, "submission_items") == 1
    # Số được dùng lại, index quay về như trước lần bị xoá
    again = create(client, [first, second], revised_ids=[first])
    assert again["versand_nr"] == 2
    assert indexes(again) == {"CODE-9": "a", "CODE-2": "0"}


def test_deleting_older_submissions_renumbers_the_rest(
    client: TestClient, conn: psycopg.Connection, drawings: list[int]
) -> None:
    first = drawings[0]
    oldest, middle, latest = (create(client, [first]) for _ in range(3))

    assert client.delete(f"/api/submissions/{oldest['submission_id']}").status_code == 204
    # Gỡ bản vẽ cuối cùng thì lần gửi cũng bị xoá
    assert client.delete(f"/api/submissions/{middle['submission_id']}/items/{first}").status_code == 204

    assert client.get(f"/api/submissions/{latest['submission_id']}").json()["versand_nr"] == 1
    assert count(conn, "submissions") == 1
    assert client.delete("/api/submissions/999999").status_code == 404


def test_delete_drawings_from_the_latest_submission(
    client: TestClient, conn: psycopg.Connection, drawings: list[int]
) -> None:
    first, second, third = drawings
    created = create(client, [first, second])
    path = f"/api/submissions/{created['submission_id']}"

    assert client.delete(f"{path}/items/{third}").status_code == 404
    assert client.delete(f"{path}/items/{first}").status_code == 204
    assert indexes(client.get(path).json()) == {"CODE-2": "0"}

    # Gỡ bản vẽ cuối cùng thì lần gửi cũng mất
    assert client.delete(f"{path}/items/{second}").status_code == 204
    assert client.get(path).status_code == 404
    assert count(conn, "submissions") == 0
