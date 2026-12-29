"""Tests for the admin console bearer-token auth (``tests/test_admin_auth.py``).

Covers the acceptance matrix:

- token configured -> ``/api/*`` without header -> 401
- token configured -> correct ``Authorization: Bearer <token>`` -> 200
- SPA shell / static assets always pass through (no auth)
- no token configured -> everything open (backward compatibility)
- wrong / malformed token -> 401
- token resolution priority: env ``KB_ADMIN_TOKEN`` > config ``[admin] token``
  > none (plus the optional ``KB_ADMIN_TOKEN_GEN=1`` auto-generate mode)
"""

from __future__ import annotations

import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kb_mcp_lite.admin import create_app
from kb_mcp_lite.admin._auth import resolve_admin_token
from kb_mcp_lite.config import get_admin_token
from kb_mcp_lite.schema import Document
from kb_mcp_lite.store.sqlite import SqliteStore

TEST_TOKEN = "test-secret-token"
AUTHED = {"Authorization": f"Bearer {TEST_TOKEN}"}
UNAUTHORIZED_BODY = {"error": {"code": 401, "message": "unauthorized"}}


def make_store(tmp_path: Path) -> SqliteStore:
    store = SqliteStore(tmp_path / "kb.db")
    store.add(
        Document(
            id="proj/sample",
            type="project",
            title="Sample Project",
            body="SQLite FTS and MCP integration",
            tags=["sqlite"],
        )
    )
    return store


# ── middleware behavior ────────────────────────────────────────────────


def test_api_without_header_is_401(tmp_path: Path) -> None:
    app = create_app(store=make_store(tmp_path), token_getter=lambda: TEST_TOKEN)
    client = TestClient(app)

    res = client.get("/api/docs")
    assert res.status_code == 401
    assert res.json() == UNAUTHORIZED_BODY


def test_api_with_correct_bearer_token_is_200(tmp_path: Path) -> None:
    app = create_app(store=make_store(tmp_path), token_getter=lambda: TEST_TOKEN)
    client = TestClient(app)

    res = client.get("/api/docs", headers=AUTHED)
    assert res.status_code == 200


def test_api_with_wrong_or_malformed_token_is_401(tmp_path: Path) -> None:
    app = create_app(store=make_store(tmp_path), token_getter=lambda: TEST_TOKEN)
    client = TestClient(app)

    bad_headers = [
        {"Authorization": "Bearer wrong-token"},
        {"Authorization": TEST_TOKEN},  # token without the Bearer prefix
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Authorization": ""},
    ]
    for headers in bad_headers:
        res = client.get("/api/docs", headers=headers)
        assert res.status_code == 401, headers
        assert res.json() == UNAUTHORIZED_BODY


def test_spa_shell_and_static_assets_passthrough(tmp_path: Path) -> None:
    app = create_app(store=make_store(tmp_path), token_getter=lambda: TEST_TOKEN)
    client = TestClient(app)

    # The SPA shell carries no data and must stay reachable without auth so
    # the token prompt can load at all.
    assert client.get("/", follow_redirects=False).status_code == 302
    res_app = client.get("/app")
    assert res_app.status_code != 401
    assert res_app.status_code in (200, 404)  # 404 only when SPA is not built
    res_favicon = client.get("/app/favicon.svg")
    assert res_favicon.status_code != 401


def test_no_token_configured_keeps_everything_open(tmp_path: Path) -> None:
    app = create_app(store=make_store(tmp_path), token_getter=lambda: None)
    client = TestClient(app)

    assert app.state.admin_auth_enabled is False
    # Backward compatibility: unauthenticated /api/* access keeps working.
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/health").status_code == 200


# ── token resolution priority ─────────────────────────────────────────


def test_env_token_takes_priority_over_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.yaml"
    cfg.write_text("admin:\n  token: from-config\n", encoding="utf-8")
    monkeypatch.setenv("KB_MCP_CONFIG", str(cfg))
    monkeypatch.setenv("KB_ADMIN_TOKEN", "from-env")

    assert get_admin_token() == "from-env"
    assert resolve_admin_token() == "from-env"


def test_config_token_used_when_env_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.yaml"
    cfg.write_text("admin:\n  token: from-config\n", encoding="utf-8")
    monkeypatch.setenv("KB_MCP_CONFIG", str(cfg))
    monkeypatch.delenv("KB_ADMIN_TOKEN", raising=False)
    monkeypatch.delenv("KB_ADMIN_TOKEN_GEN", raising=False)

    assert get_admin_token() == "from-config"

    app = create_app(store=make_store(tmp_path))
    assert app.state.admin_auth_enabled is True
    client = TestClient(app)
    assert client.get("/api/docs").status_code == 401
    ok = client.get("/api/docs", headers={"Authorization": "Bearer from-config"})
    assert ok.status_code == 200


def test_no_token_anywhere_returns_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = tmp_path / "config.yaml"
    cfg.write_text("embedding:\n  url: http://localhost:11434/v1\n", encoding="utf-8")
    monkeypatch.setenv("KB_MCP_CONFIG", str(cfg))
    monkeypatch.delenv("KB_ADMIN_TOKEN", raising=False)
    monkeypatch.delenv("KB_ADMIN_TOKEN_GEN", raising=False)

    assert get_admin_token() is None
    assert resolve_admin_token() is None


def test_generate_mode_writes_admin_token_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KB_MCP_HOME", str(tmp_path / "kbhome"))
    monkeypatch.delenv("KB_ADMIN_TOKEN", raising=False)
    monkeypatch.delenv("KB_MCP_CONFIG", raising=False)
    monkeypatch.setenv("KB_ADMIN_TOKEN_GEN", "1")

    token = resolve_admin_token()
    assert isinstance(token, str) and len(token) >= 32

    path = tmp_path / "kbhome" / "admin-token"
    assert path.exists()
    assert path.read_text(encoding="utf-8").strip() == token
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
