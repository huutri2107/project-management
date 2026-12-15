from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


def test_without_static_dir_root_returns_404(client: TestClient) -> None:
    assert client.get("/").status_code == 404


def test_with_static_dir_serves_assets_and_spa_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    static_dir = tmp_path / "static"
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True)
    (static_dir / "index.html").write_text("<html><body>SPA</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok')", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    monkeypatch.setenv("STATIC_DIR", str(static_dir))
    get_settings.cache_clear()
    spa_client = TestClient(create_app())

    root_res = spa_client.get("/")
    assert root_res.status_code == 200
    assert "SPA" in root_res.text

    asset_res = spa_client.get("/assets/app.js")
    assert asset_res.status_code == 200
    assert "console.log('ok')" in asset_res.text

    route_res = spa_client.get("/du-an/nap-file")
    assert route_res.status_code == 200
    assert "SPA" in route_res.text

    api_res = spa_client.get("/api/nonexistent")
    assert api_res.status_code == 404

    live_res = spa_client.get("/health/live")
    assert live_res.status_code == 200
    assert live_res.json() == {"status": "ok"}

    traversal_res = spa_client.get("/%2e%2e/secret.txt")
    assert traversal_res.status_code == 200
    assert "secret" not in traversal_res.text
    assert "SPA" in traversal_res.text
