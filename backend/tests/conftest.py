"""Test không bao giờ dùng database thật trong `.env`.

Đặt TEST_DATABASE_URL (một Postgres dùng tạm) để chạy các test cần database;
không đặt thì các test đó được bỏ qua.
"""

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app.core.config import ROOT_DIR, get_settings
from app.core.accounts import Session, current_user
from app.core.db import workspace
from app.core.migrate import run_migrations
from app.main import app

# Cổng 1 không có ai nghe: kết nối thất bại ngay
UNREACHABLE_DATABASE_URL = "postgresql://test:test@127.0.0.1:1/test"


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", UNREACHABLE_DATABASE_URL)
    monkeypatch.setenv("ACCOUNTS_DATABASE_URL", UNREACHABLE_DATABASE_URL)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    get_settings.cache_clear()
    # Existing service tests also call file helpers outside HTTP requests.
    token = workspace.set("public")
    try:
        yield
    finally:
        workspace.reset(token)
        get_settings.cache_clear()


@pytest.fixture
def test_database_url(monkeypatch: pytest.MonkeyPatch) -> str:
    """Trỏ app vào database tạm của TEST_DATABASE_URL."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("cần TEST_DATABASE_URL")
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    return url


@pytest.fixture
def empty_database(test_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Database trống riêng trên server của TEST_DATABASE_URL, xoá sau test; app trỏ vào đó.

    Không đụng tới bảng có sẵn ở server.
    """
    name = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(test_database_url, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
    url = make_conninfo(test_database_url, dbname=name)
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    yield url
    with psycopg.connect(test_database_url, autocommit=True) as admin:
        admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def database(empty_database: str) -> str:
    """Database trống đã chạy migration."""
    run_migrations()
    return empty_database


@pytest.fixture
def as_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise the original project APIs as the owner, without a real account."""
    owner = Session(user_id=uuid.uuid4(), username="owner", is_admin=True,
                    session_id=uuid.uuid4(), expires_at=4102444800)
    monkeypatch.setitem(app.dependency_overrides, current_user, lambda: owner)


@pytest.fixture
def client(as_owner: None) -> TestClient:
    return TestClient(app, headers={"x-workspace-request": "1"})


@pytest.fixture(scope="session")
def sample_xlsm() -> Path:
    """File Excel thật, không commit: nơi không có (CI) thì test cần nó được bỏ qua."""
    path = ROOT_DIR / "samples" / "P26_MZT09_U5L2-HBN_Planliste_BP_XXXX1.xlsm"
    if not path.is_file():
        pytest.skip("cần file mẫu trong samples/")
    return path
