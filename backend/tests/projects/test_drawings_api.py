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
