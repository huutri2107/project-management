import hashlib
import secrets

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import connect
from app.main import create_app


@pytest.mark.parametrize("use_env_key", [True, False])
def test_online_setup_and_workspace_isolation(empty_database, monkeypatch, use_env_key):
    code = secrets.token_urlsafe(32)
    monkeypatch.setenv("ACCOUNTS_DATABASE_URL", empty_database)
    monkeypatch.setenv("LOCAL_ADMIN_SETUP", "false")
    monkeypatch.setenv("ADMIN_SETUP_KEY", code if use_env_key else "")
    monkeypatch.setenv("SECURE_COOKIES", "true")
    get_settings.cache_clear()
    headers = {"X-Workspace-Request": "1"}
    with TestClient(create_app(), base_url="https://testserver", headers=headers) as client:
        assert client.get("/api/projects").status_code == 401
        assert client.get("/api/auth/session").json()["setup"] is True
        owner = {"username": "owner", "password": secrets.token_urlsafe(16), "setup_key": code}
        with connect() as db:
            db.execute("INSERT INTO projects (project_id) VALUES ('OWNER')")
            db.execute(
                "INSERT INTO pm_auth.setup_code (code_hash, expires_at) VALUES (%s, now() - interval '1 hour')",
                (hashlib.sha256(code.encode()).digest(),),
            )
        if not use_env_key:
            assert client.post("/api/auth/setup", json=owner).status_code == 403
            with connect() as db:
                db.execute("UPDATE pm_auth.setup_code SET expires_at = now() + interval '1 hour'")
        assert client.post("/api/auth/setup", json={**owner, "setup_key": "incorrect"}).status_code == 403
        assert client.post("/api/auth/setup", json=owner).status_code == 204
        assert client.post("/api/auth/setup", json=owner).status_code == 409
        with connect() as db:
            assert db.execute("SELECT 1 FROM pm_auth.setup_code").fetchone() is None
        client.headers["X-Workspace-Session"] = client.get("/api/auth/session").json()["user"]["session_id"]
        assert client.get("/api/projects").json()[0]["project_id"] == "OWNER"
        member = {"username": "member", "password": secrets.token_urlsafe(16)}
        assert client.post("/api/auth/users", json=member).status_code == 201
        assert client.post("/api/auth/login", json=member).status_code == 204
        assert client.get("/api/projects").status_code == 401
        client.headers["X-Workspace-Session"] = client.get("/api/auth/session").json()["user"]["session_id"]
        assert client.get("/api/projects").json() == []
        assert client.get("/api/auth/users").status_code == 403
