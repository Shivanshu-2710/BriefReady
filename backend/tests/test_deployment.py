from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.core.config import Settings
from app.main import create_app


class NoopProvider:
    async def extract(self, request_text: str, repair_feedback: str | None = None):
        raise AssertionError("The provider should not be called by deployment smoke tests.")

    async def aclose(self) -> None:
        return None


def test_root_reports_frontend_not_built_when_dist_is_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(main_module, "FRONTEND_DIST_DIR", tmp_path / "missing-dist")
    app = create_app(settings=Settings(app_environment="test"), provider=NoopProvider())

    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 503
    assert response.json()["frontend"] == "not_built"


def test_built_frontend_is_served_and_api_paths_remain_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text(
        '<!doctype html><html><body><div id="root">BriefReady build</div></body></html>',
        encoding="utf-8",
    )
    (assets / "app.js").write_text("console.info('briefready');", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    monkeypatch.setattr(main_module, "FRONTEND_DIST_DIR", dist)
    app = create_app(settings=Settings(app_environment="test"), provider=NoopProvider())

    with TestClient(app) as client:
        root = client.get("/")
        asset = client.get("/assets/app.js")
        favicon = client.get("/favicon.svg")
        health = client.get("/health")
        unknown_api = client.get("/api/v1/does-not-exist")
        spa_fallback = client.get("/a-client-side-route")

    assert root.status_code == 200 and "BriefReady build" in root.text
    assert asset.status_code == 200 and "briefready" in asset.text
    assert favicon.status_code == 200 and "<svg" in favicon.text
    assert health.status_code == 200 and health.json()["status"] == "ok"
    assert unknown_api.status_code == 404
    assert "BriefReady build" not in unknown_api.text
    assert spa_fallback.status_code == 200 and "BriefReady build" in spa_fallback.text


def test_security_headers_are_present_on_api_responses() -> None:
    app = create_app(settings=Settings(app_environment="test"), provider=NoopProvider())

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in response.headers["permissions-policy"]


def test_production_enables_hsts() -> None:
    app = create_app(settings=Settings(app_environment="production"), provider=NoopProvider())

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
