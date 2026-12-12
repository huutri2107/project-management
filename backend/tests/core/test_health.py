import pytest
from fastapi.testclient import TestClient

from app.core import health


@pytest.mark.parametrize("path", ["/health", "/api/health"])
def test_health_reports_database_error(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


@pytest.mark.parametrize("path", ["/health", "/api/health"])
def test_health_ok(client: TestClient, monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    monkeypatch.setattr(health, "check_database", lambda: True)
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_live_does_not_need_database(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200


def test_health_with_real_database(client: TestClient, test_database_url: str) -> None:
    assert client.get("/health").json() == {"status": "ok", "database": "ok"}
