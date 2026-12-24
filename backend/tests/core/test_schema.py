"""Schema thật trong backend/migrations/."""

from collections.abc import Iterator

import psycopg
import pytest

from app.core.db import connect
from app.core.migrate import run_migrations

# Database chỉ có đúng các cột này
COLUMNS = {
    "project_planlistes": {"project_id", "original", "sources"},
    "projects": {"project_id", "project_name", "start_date", "recipient", "created_at", "sections_seeded"},
    "drawings": {"drawing_id", "project_id", "drawing_code", "drawing_name", "section", "sort_order"},
    "drawing_sections": {"section_id", "project_id", "name", "sort_order"},
    "submissions": {
        "submission_id", "project_id", "versand_nr", "submission_date", "duration_days", "status", "format",
        "channel", "additional_cost", "overtime", "subject", "team_id", "overtime_hours", "extra_charge_id",
        "note", "extra_notes",
    },
    "submission_items": {"submission_id", "drawing_id", "revision_index", "assigned_team_id"},
    "submission_extra_teams": {"submission_id", "team_id"},
    "teams": {"team_id", "team_name"},
    "collecting_hours_files": {"submission_id", "file_extension", "original_name", "uploaded_at"},
}


@pytest.fixture
def conn(database: str) -> Iterator[psycopg.Connection]:
    """Database đã chạy migration, có sẵn 2 dự án, mỗi dự án 1 bản vẽ và lần gửi 1."""
    with connect(autocommit=True) as conn:
        for project in ("A", "B"):
            conn.execute("INSERT INTO projects (project_id) VALUES (%s)", (project,))
            add_drawing(conn, project, "CODE-1")
            add_submission(conn, project, 1)
        yield conn


def add_drawing(conn: psycopg.Connection, project: str, code: str) -> int:
    return conn.execute(
        "INSERT INTO drawings (project_id, drawing_code) VALUES (%s, %s) RETURNING drawing_id",
        (project, code),
    ).fetchone()["drawing_id"]


def add_submission(conn: psycopg.Connection, project: str, versand_nr: int, **values: object) -> int:
    row = {
        "project_id": project,
        "versand_nr": versand_nr,
        "submission_date": "2026-12-12",
        "status": "V",
        "format": "S",
        "channel": "M",
    } | values
    return conn.execute(
        f"INSERT INTO submissions ({', '.join(row)}) VALUES ({', '.join(['%s'] * len(row))}) RETURNING submission_id",
        list(row.values()),
    ).fetchone()["submission_id"]


def add_item(conn: psycopg.Connection, submission: int, drawing: int, index: str = "0") -> None:
    conn.execute(
        "INSERT INTO submission_items (submission_id, drawing_id, revision_index) VALUES (%s, %s, %s)",
        (submission, drawing, index),
    )


def ids(conn: psycopg.Connection, project: str) -> tuple[int, int]:
    """(submission_id, drawing_id) mà fixture đã tạo cho dự án."""
    row = conn.execute(
        "SELECT s.submission_id, d.drawing_id FROM submissions s"
        " JOIN drawings d USING (project_id) WHERE project_id = %s",
        (project,),
    ).fetchone()
    return row["submission_id"], row["drawing_id"]


def count(conn: psycopg.Connection, table: str) -> int:
    return conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]


def test_empty_database(empty_database: str) -> None:
    assert run_migrations() == [
        "001_schema.sql",
        "002_submission_duration.sql",
        "003_submission_date_end.sql",
        "004_numeric_revision_index.sql",
        "005_submission_charge_flags.sql",
        "006_submission_subject.sql",
        "007_renumber_submissions_by_end_date.sql",
        "008_assigned_teams.sql",
        "009_teams_rls.sql",
        "010_collecting_hours.sql",
        "011_overtime_hours.sql",
        "012_unbounded_overtime_hours.sql",
        "013_extra_charge_id.sql",
        "014_collecting_hours_rls.sql",
        "015_project_created_at.sql",
        "016_drawing_sort_order.sql",
        "017_drawing_sections.sql",
        "018_project_planlistes.sql",
        "019_submission_note.sql",
        "020_submission_teams.sql",
        "021_submission_extra_notes.sql",
    ]
    assert run_migrations() == []

    with connect() as conn:
        columns: dict[str, set[str]] = {}
        for row in conn.execute(
            "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public'"
        ):
            columns.setdefault(row["table_name"], set()).add(row["column_name"])
        assert columns == COLUMNS | {"schema_migrations": {"name", "applied_at"}}
        unprotected = conn.execute(
            "SELECT relname FROM pg_class"
            " WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' AND NOT relrowsecurity"
        ).fetchall()
        assert unprotected == []
        indexes = {
            row["indexdef"].split(" USING btree ")[1]
            for row in conn.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = 'public'")
        }
    assert {"(project_id, submission_date)", "(submission_date)", "(drawing_id)"} <= indexes


def test_versand_nr_is_unique_per_project(conn: psycopg.Connection) -> None:
    add_submission(conn, "A", 2)
    add_submission(conn, "B", 2)
    with pytest.raises(psycopg.errors.UniqueViolation):
        add_submission(conn, "A", 2)


def test_drawing_appears_once_per_submission(conn: psycopg.Connection) -> None:
    submission, drawing = ids(conn, "A")
    add_item(conn, submission, drawing, "0")
    with pytest.raises(psycopg.errors.UniqueViolation):
        add_item(conn, submission, drawing, "a")


def test_project_and_drawing_duplicates(conn: psycopg.Connection) -> None:
    for statement in (
        "INSERT INTO projects (project_id) VALUES ('A')",
        "INSERT INTO drawings (project_id, drawing_code) VALUES ('A', 'CODE-1')",
    ):
        with pytest.raises(psycopg.errors.UniqueViolation):
            conn.execute(statement)


@pytest.mark.parametrize(
    "values", [{"status": "X"}, {"format": "X"}, {"channel": "X"}, {"versand_nr": 0}]
)
def test_invalid_submission_values(conn: psycopg.Connection, values: dict) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        add_submission(conn, "A", values.pop("versand_nr", 2), **values)


@pytest.mark.parametrize("column", ["submission_date", "status", "format", "channel"])
def test_required_submission_values(conn: psycopg.Connection, column: str) -> None:
    with pytest.raises(psycopg.errors.NotNullViolation):
        add_submission(conn, "A", 2, **{column: None})


def test_submission_duration_defaults_to_one_day_and_is_bounded(conn: psycopg.Connection) -> None:
    submission, _ = ids(conn, "A")
    assert conn.execute(
        "SELECT duration_days FROM submissions WHERE submission_id = %s", (submission,)
    ).fetchone() == {"duration_days": 1}
    for duration in (0, 366):
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE submissions SET duration_days = %s WHERE submission_id = %s",
                (duration, submission),
            )


def test_revision_index(conn: psycopg.Connection) -> None:
    submission, drawing = ids(conn, "A")
    for bad in ("", "0.0", "A", "a "):
        with pytest.raises(psycopg.errors.CheckViolation):
            add_item(conn, submission, drawing, bad)
    add_item(conn, submission, drawing, "d")
    conn.execute(
        "UPDATE submission_items SET revision_index = '1' WHERE submission_id = %s AND drawing_id = %s",
        (submission, drawing),
    )


def test_delete_rules(conn: psycopg.Connection) -> None:
    """Chừa đường cho sửa/xoá sau này mà không tự xoá dữ liệu đã gửi."""
    submission, drawing = ids(conn, "A")
    add_item(conn, submission, drawing)
    for statement in ("DELETE FROM drawings WHERE project_id = 'A'", "DELETE FROM projects WHERE project_id = 'A'"):
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            conn.execute(statement)

    conn.execute("DELETE FROM submissions WHERE submission_id = %s", (submission,))
    assert count(conn, "submission_items") == 0
    conn.execute("DELETE FROM drawings WHERE drawing_id = %s", (drawing,))
