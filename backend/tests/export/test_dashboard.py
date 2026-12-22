from io import BytesIO

from openpyxl import Workbook
from planliste_factory import PROJECT_ID, planliste_bytes

from app.core.db import connect
from app.export.bills import hours_file


def hours_book(hours, project=PROJECT_ID):
    book = Workbook()
    sheet = book.active
    sheet.title = "Project Detail"
    sheet.append(["user_name", "project", "date", "task", "hour"])
    for value in hours:
        sheet.append(["name", project, "2026-03-02", "CODE-1", value])
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def test_project_dashboard(database, client):
    path = f"/api/projects/{PROJECT_ID}/dashboard"
    assert client.get(path).status_code == 404
    content = planliste_bytes({"G35": 0, "H32": "a", "C36": "NOT-SENT"})
    response = client.post("/api/projects/import/confirm", files={"file": ("a.xlsx", content)})
    assert response.status_code == 201
    with connect() as conn:
        conn.execute("INSERT INTO projects (project_id) VALUES ('EMPTY')")
        conn.execute(
            "UPDATE submissions SET additional_cost = true, overtime = true,"
            " overtime_hours = CASE WHEN versand_nr = 1 THEN 2.75 END"
        )
        ids = conn.execute("SELECT submission_id FROM submissions ORDER BY versand_nr").fetchall()
    empty = client.get("/api/projects/EMPTY/dashboard").json()
    assert empty == {
        "teams": [],
        "status": {"V": 0, "P": 0, "F": 0}, "unsubmitted": 0, "nt_hours": 0, "ot_hours": 0,
        "pending_nt": 0, "pending_ot": 0, "unreadable_nt": 0,
    }

    def upload(index, payload):
        url = f"/api/submissions/{ids[index]['submission_id']}/collecting-hours"
        assert client.post(url, files={"file": ("hours.xlsx", payload)}).status_code == 201

    upload(0, hours_book(["1,25", 2]))
    assert client.get(path).json() == {
        "teams": [{"team_id": None, "team_name": None, "drawing_count": 2, "submission_count": 2}],
        "status": {"V": 1, "P": 1, "F": 0}, "unsubmitted": 1, "nt_hours": 3.25, "ot_hours": 2.75,
        "pending_nt": 1, "pending_ot": 1, "unreadable_nt": 0,
    }
    upload(1, hours_book([4.5]))
    upload(0, hours_book([10]))
    with connect() as conn:
        conn.execute("UPDATE submissions SET status = 'F' WHERE versand_nr = 2")
    updated = client.get(path).json()
    assert updated["status"] == {"V": 1, "P": 0, "F": 1}
    assert updated["nt_hours"] == 14.5
    assert updated["pending_nt"] == 0
    hours_file(ids[1]["submission_id"], "xlsx").unlink()
    # A Planliste is not an hours file. Reject it before replacing the valid upload.
    url = f"/api/submissions/{ids[0]['submission_id']}/collecting-hours"
    assert client.post(url, files={"file": ("wrong.xlsx", content)}).status_code == 422
    assert client.get(path).json()["nt_hours"] == 10
    # An unreadable file already on disk must not hide the other dashboard metrics.
    hours_file(ids[0]["submission_id"], "xlsx").write_bytes(content)
    partial = client.get(path).json()
    assert partial["unreadable_nt"] == 2
    assert partial["ot_hours"] == 2.75
    assert partial["nt_hours"] == 0


def test_team_shares_count_drawings_by_latest_submission(database, client):
    for project in (PROJECT_ID, "OTHER"):
        data = planliste_bytes({
            "B2": project, "G35": 0, "H32": "a", "C36": "CODE-3", "G36": 0, "C37": "UNSENT",
        })
        assert client.post("/api/projects/import/confirm", files={"file": ("a.xlsx", data)}).status_code == 201
    path = f"/api/projects/{PROJECT_ID}/dashboard"
    with connect() as conn:
        teams = conn.execute("SELECT team_id, team_name FROM teams ORDER BY team_id").fetchall()
        conn.execute("UPDATE submissions SET team_id = %s WHERE versand_nr = 1", (teams[0]["team_id"],))
    # The second submission takes over CODE-1. Do not count UNSENT or the earlier revision.
    assert client.get(path).json()["teams"] == [
        teams[0] | {"drawing_count": 2, "submission_count": 1},
        {"team_id": None, "team_name": None, "drawing_count": 1, "submission_count": 1},
    ]
    with connect() as conn:
        conn.execute("UPDATE submissions SET team_id = %s WHERE versand_nr = 2", (teams[1]["team_id"],))
    result = client.get(path).json()
    assert result["teams"] == [teams[0] | {"drawing_count": 2, "submission_count": 1}, teams[1] | {"drawing_count": 1, "submission_count": 1}]
    assert result["unsubmitted"] == 1
    assert sum(row["drawing_count"] for row in result["teams"]) == sum(result["status"].values())
    with connect() as conn:
        conn.execute("UPDATE submissions SET team_id = %s", (teams[0]["team_id"],))
    assert client.get(path).json()["teams"] == [teams[0] | {"drawing_count": 3, "submission_count": 2}]


def test_team_submissions_include_empty_sends(database, client):
    # Only the first submission has drawings. Both count toward the project's submissions.
    data = planliste_bytes({"G35": 0})
    assert client.post("/api/projects/import/confirm", files={"file": ("a.xlsx", data)}).status_code == 201
    with connect() as conn:
        team = conn.execute("SELECT team_id, team_name FROM teams ORDER BY team_id LIMIT 1").fetchone()
        conn.execute("UPDATE submissions SET team_id = %s WHERE versand_nr = 2", (team["team_id"],))
    result = client.get(f"/api/projects/{PROJECT_ID}/dashboard").json()
    assert result["teams"] == [
        team | {"drawing_count": 0, "submission_count": 1},
        {"team_id": None, "team_name": None, "drawing_count": 2, "submission_count": 1},
    ]


def test_dashboard_hours_across_projects(database, client):
    path = "/api/dashboard/hours"
    assert client.get(path).json() == {
        "nt_hours": 0, "ot_hours": 0, "pending_nt": 0, "unreadable_nt": 0, "pending_ot": 0,
    }
    for project, hours, overtime in [(PROJECT_ID, [1, "2,25"], 1.5), ("OTHER", [4.5], 2.75)]:
        data = planliste_bytes({"B2": project, "G35": 0, "H32": "a"})
        assert client.post("/api/projects/import/confirm", files={"file": ("a.xlsx", data)}).status_code == 201
        with connect() as conn:
            row = conn.execute(
                "UPDATE submissions SET additional_cost = true, overtime = true, overtime_hours = %s"
                " WHERE project_id = %s AND versand_nr = 1 RETURNING submission_id",
                (overtime, project),
            ).fetchone()
        url = f"/api/submissions/{row['submission_id']}/collecting-hours"
        assert client.post(url, files={"file": ("hours.xlsx", hours_book(hours, project))}).status_code == 201
    assert client.get(path).json() == {
        "nt_hours": 7.75, "ot_hours": 4.25, "pending_nt": 0, "unreadable_nt": 0, "pending_ot": 0,
    }
    with connect() as conn:
        conn.execute("UPDATE submissions SET additional_cost = true, overtime = true WHERE versand_nr = 2")
    hours_file(row["submission_id"], "xlsx").unlink()
    assert client.get(path).json() == {
        "nt_hours": 3.25, "ot_hours": 4.25, "pending_nt": 2, "unreadable_nt": 1, "pending_ot": 2,
    }
