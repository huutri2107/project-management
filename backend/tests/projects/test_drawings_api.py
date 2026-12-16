"""API danh sách bản vẽ của mọi dự án."""

from fastapi.testclient import TestClient

from app.core.db import connect


def test_list_drawings_across_projects(database: str, client: TestClient) -> None:
    with connect(autocommit=True) as conn:
        conn.execute(
            "INSERT INTO projects (project_id) VALUES ('P_B'), ('P_A')"
        )
        sent, *_ = [
            conn.execute(
                "INSERT INTO drawings (project_id, drawing_code) VALUES (%s, %s) RETURNING drawing_id",
                drawing,
            ).fetchone()["drawing_id"]
            for drawing in [("P_B", "B-1"), ("P_A", "A-2"), ("P_A", "A-1")]
        ]
        submission = conn.execute(
            "INSERT INTO submissions (project_id, versand_nr, submission_date, status, format, channel)"
            " VALUES ('P_B', 7, '2026-03-06', 'V', 'S', 'M') RETURNING submission_id"
        ).fetchone()["submission_id"]
        conn.execute(
            "INSERT INTO submission_items (submission_id, drawing_id, revision_index) VALUES (%s, %s, 'a')",
            (submission, sent),
        )

    response = client.get("/api/drawings")

    assert response.status_code == 200
    rows = response.json()
    # Theo dự án, rồi theo thứ tự nạp (không theo mã)
    assert [(row["project_id"], row["drawing_code"]) for row in rows] == [
        ("P_A", "A-2"),
        ("P_A", "A-1"),
        ("P_B", "B-1"),
    ]
    assert (rows[2]["current_index"], rows[2]["last_versand_nr"]) == ("a", 7)
    assert (rows[0]["current_index"], rows[0]["last_versand_nr"]) == (None, None)


def test_create_drawing_in_the_middle(database: str, client: TestClient) -> None:
    with connect(autocommit=True) as conn:
        conn.execute("INSERT INTO projects (project_id) VALUES ('P_ORDER')")
        ids = [
            conn.execute(
                "INSERT INTO drawings (project_id, drawing_code, section, sort_order)"
                " VALUES ('P_ORDER', %s, 'A', %s) RETURNING drawing_id",
                (code, position),
            ).fetchone()["drawing_id"]
            for position, code in enumerate(("A-1", "A-2", "A-3"), start=1)
        ]

    response = client.post(
        "/api/projects/P_ORDER/drawings",
        json={
            "drawing_code": "A-2b",
            "drawing_name": "Inserted",
            "after_drawing_id": ids[1],
        },
    )

    assert response.status_code == 201, response.text
    project = client.get("/api/projects/P_ORDER").json()
    assert [drawing["drawing_code"] for drawing in project["drawings"]] == [
        "A-1",
        "A-2",
        "A-2b",
        "A-3",
    ]


def test_move_drawing_swaps_inside_the_block_only(database: str, client: TestClient) -> None:
    with connect(autocommit=True) as conn:
        conn.execute("INSERT INTO projects (project_id) VALUES ('P_MOVE')")
        ids = [
            conn.execute(
                "INSERT INTO drawings (project_id, drawing_code, section, sort_order)"
                " VALUES ('P_MOVE', %s, %s, %s) RETURNING drawing_id",
                (code, section, position),
            ).fetchone()["drawing_id"]
            for position, (code, section) in enumerate(
                (("A-1", "A"), ("A-2", "A"), ("B-1", "B")), start=1
            )
        ]

    def codes() -> list[str]:
        project = client.get("/api/projects/P_MOVE").json()
        return [drawing["drawing_code"] for drawing in project["drawings"]]

    # Sang block khác là lỗi, không tự đổi chỗ
    assert client.patch(f"/api/drawings/{ids[2]}/move", json={"direction": "up"}).status_code == 409
    assert codes() == ["A-1", "A-2", "B-1"]

    assert client.patch(f"/api/drawings/{ids[1]}/move", json={"direction": "up"}).status_code == 204
    assert codes() == ["A-2", "A-1", "B-1"]

    # Đầu block thì không còn gì để đổi; cuối block cũng vậy
    assert client.patch(f"/api/drawings/{ids[1]}/move", json={"direction": "up"}).status_code == 204
    assert codes() == ["A-2", "A-1", "B-1"]
    assert client.patch(f"/api/drawings/{ids[0]}/move", json={"direction": "down"}).status_code == 409


def test_section_titles_can_be_renamed_added_and_deleted(database: str, client: TestClient) -> None:
    with connect(autocommit=True) as conn:
        conn.execute("INSERT INTO projects (project_id) VALUES ('P_SEC')")
        section_a, section_b = [
            conn.execute(
                "INSERT INTO drawing_sections (project_id, name, sort_order)"
                " VALUES ('P_SEC', %s, %s) RETURNING section_id",
                (name, position),
            ).fetchone()["section_id"]
            for name, position in (("Block A", 1), ("Block B", 5))
        ]
        drawing_ids = [
            conn.execute(
                "INSERT INTO drawings (project_id, drawing_code, section, sort_order)"
                " VALUES ('P_SEC', %s, %s, %s) RETURNING drawing_id",
                (code, section, position),
            ).fetchone()["drawing_id"]
            for code, section, position in (
                ("A-1", "Block A", 2),
                ("A-2", "Block A", 3),
                ("B-1", "Block B", 6),
            )
        ]

    def detail() -> dict:
        return client.get("/api/projects/P_SEC").json()

    assert [(s["name"], s["sort_order"]) for s in detail()["sections"]] == [("Block A", 1), ("Block B", 5)]

    # Đổi tên tiêu đề: các bản vẽ bên dưới đổi theo
    response = client.patch(f"/api/sections/{section_a}", json={"name": "  Fundament  "})
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Fundament"
    assert [d["section"] for d in detail()["drawings"]] == ["Fundament", "Fundament", "Block B"]

    # Chèn bản vẽ vào giữa: thuộc nhóm phía trên nó
    response = client.post(
        "/api/projects/P_SEC/drawings",
        json={"drawing_code": "A-1b", "after_drawing_id": drawing_ids[0]},
    )
    assert response.status_code == 201, response.text
    assert response.json()["section"] == "Fundament"
    assert [d["drawing_code"] for d in detail()["drawings"]] == ["A-1", "A-1b", "A-2", "B-1"]

    # Thêm bản vẽ vào cuối: thuộc nhóm cuối cùng
    response = client.post("/api/projects/P_SEC/drawings", json={"drawing_code": "B-2"})
    assert response.status_code == 201, response.text
    assert response.json()["section"] == "Block B"

    # Chèn tiêu đề mới ngay dưới Block B: bản vẽ bên dưới chuyển sang nhóm mới
    response = client.post(
        "/api/projects/P_SEC/sections", json={"name": "Block C", "after_section_id": section_b}
    )
    assert response.status_code == 201, response.text
    section_c = response.json()["section_id"]
    assert [(s["name"], s["sort_order"]) for s in detail()["sections"]] == [
        ("Fundament", 1),
        ("Block B", 5),
        ("Block C", 6),
    ]
    assert [d["section"] for d in detail()["drawings"]] == [
        "Fundament",
        "Fundament",
        "Fundament",
        "Block C",
        "Block C",
    ]

    # Xoá tiêu đề: bản vẽ quay về nhóm phía trên
    assert client.delete(f"/api/sections/{section_c}").status_code == 204
    assert [d["section"] for d in detail()["drawings"]] == [
        "Fundament",
        "Fundament",
        "Fundament",
        "Block B",
        "Block B",
    ]

    # Thêm tiêu đề vào cuối sheet
    response = client.post("/api/projects/P_SEC/sections", json={"name": "Block D"})
    assert response.status_code == 201, response.text
    assert response.json()["sort_order"] == 9

    # Tiêu đề nhóm chặn đổi chỗ ra ngoài block (không báo lỗi); đổi chỗ bên trong vẫn được
    before = [d["drawing_code"] for d in detail()["drawings"]]
    assert client.patch(f"/api/drawings/{drawing_ids[0]}/move", json={"direction": "up"}).status_code == 204
    assert [d["drawing_code"] for d in detail()["drawings"]] == before
    assert client.patch(f"/api/drawings/{drawing_ids[0]}/move", json={"direction": "down"}).status_code == 204
    assert [d["drawing_code"] for d in detail()["drawings"]] == ["A-1b", "A-1", "A-2", "B-1", "B-2"]

    assert client.patch("/api/sections/999999", json={"name": "x"}).status_code == 404
    assert client.delete("/api/sections/999999").status_code == 404
    assert client.patch(f"/api/sections/{section_a}", json={"name": "   "}).status_code == 422
    assert client.post("/api/projects/NOPE/sections", json={"name": "x"}).status_code == 404
    assert (
        client.post(
            "/api/projects/P_SEC/sections", json={"name": "x", "after_section_id": 999999}
        ).status_code
        == 422
    )


def test_drawing_can_be_inserted_under_a_section(database: str, client: TestClient) -> None:
    with connect(autocommit=True) as conn:
        conn.execute("INSERT INTO projects (project_id) VALUES ('P_INS')")
        section_a, section_b = [
            conn.execute(
                "INSERT INTO drawing_sections (project_id, name, sort_order)"
                " VALUES ('P_INS', %s, %s) RETURNING section_id",
                (name, position),
            ).fetchone()["section_id"]
            for name, position in (("Block A", 1), ("Block B", 4))
        ]
        conn.execute(
            "INSERT INTO drawings (project_id, drawing_code, section, sort_order)"
            " VALUES ('P_INS', 'A-1', 'Block A', 2), ('P_INS', 'B-1', 'Block B', 5)"
        )

    def detail() -> dict:
        return client.get("/api/projects/P_INS").json()

    # Chèn ngay dưới tiêu đề: bản vẽ mới thuộc đúng nhóm đó
    response = client.post(
        "/api/projects/P_INS/drawings",
        json={"drawing_code": "A-2", "after_section_id": section_a},
    )
    assert response.status_code == 201, response.text
    assert response.json()["section"] == "Block A"
    # Chèn ngay dưới tiêu đề, nên đứng trước các bản vẽ đang có của nhóm
    assert [d["drawing_code"] for d in detail()["drawings"]] == ["A-2", "A-1", "B-1"]

    # Nhóm chưa có bản vẽ nào cũng chèn được
    response = client.post(
        "/api/projects/P_INS/drawings",
        json={"drawing_code": "B-2", "after_section_id": section_b},
    )
    assert response.status_code == 201, response.text
    assert response.json()["section"] == "Block B"
    assert [d["drawing_code"] for d in detail()["drawings"]] == ["A-2", "A-1", "B-2", "B-1"]

    assert (
        client.post(
            "/api/projects/P_INS/drawings",
            json={"drawing_code": "X", "after_section_id": 999999},
        ).status_code
        == 422
    )
    # Chỉ được chọn một dòng để chèn sau
    assert (
        client.post(
            "/api/projects/P_INS/drawings",
            json={
                "drawing_code": "X",
                "after_section_id": section_a,
                "after_drawing_id": 999999,
            },
        ).status_code
        == 422
    )
