from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

from app.core.db import connect
from app.core.migrate import run_migrations


@pytest.fixture
def clean_database(test_database_url: str) -> Iterator[None]:
    def drop() -> None:
        with connect() as conn:
            conn.execute("DROP TABLE IF EXISTS schema_migrations, mig_a, mig_b")

    drop()
    yield
    drop()


def table_exists(name: str) -> bool:
    with connect() as conn:
        return conn.execute("SELECT to_regclass(%s) AS t", (name,)).fetchone()["t"] is not None


def test_no_migration_files_does_not_connect(tmp_path: Path) -> None:
    # DATABASE_URL đang trỏ tới nơi không kết nối được
    assert run_migrations(tmp_path) == []


def test_each_migration_runs_once(clean_database: None, tmp_path: Path) -> None:
    (tmp_path / "001_a.sql").write_text("CREATE TABLE mig_a (x int); INSERT INTO mig_a VALUES (1);")
    assert run_migrations(tmp_path) == ["001_a.sql"]
    assert run_migrations(tmp_path) == []

    (tmp_path / "002_b.sql").write_text("CREATE TABLE mig_b (x int);")
    assert run_migrations(tmp_path) == ["002_b.sql"]


def test_failed_migration_is_rolled_back(clean_database: None, tmp_path: Path) -> None:
    file = tmp_path / "001_a.sql"
    file.write_text("CREATE TABLE mig_a (x int); SELECT 1/0;")

    with pytest.raises(psycopg.errors.DivisionByZero):
        run_migrations(tmp_path)
    assert not table_exists("mig_a")

    file.write_text("CREATE TABLE mig_a (x int);")
    assert run_migrations(tmp_path) == ["001_a.sql"]
