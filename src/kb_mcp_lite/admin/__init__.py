"""FastAPI admin console for kb-mcp.

Serves the SPA built from ``web/`` (output lives in ``static/app/``) plus the
JSON API under ``/api/*``. There are no server-side rendered pages anymore.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from kb_mcp_lite.admin._auth import TokenGetter
from kb_mcp_lite.admin._helpers import create_default_store
from kb_mcp_lite.store.sqlite import SqliteStore

logger = logging.getLogger("kb_mcp_lite.admin")

_THIS_DIR = Path(__file__).resolve().parent
PACKAGE_DIR = _THIS_DIR.parent  # kb_mcp_lite/
STATIC_DIR = PACKAGE_DIR / "static"
STATIC_APP_DIR = STATIC_DIR / "app"


class ApiDocCreate(BaseModel):
    id: str = ""
    type: str = Field(min_length=1)
    title: str = Field(min_length=1)
    tags: list[str] | None = None
    source: str | None = None
    body: str = ""


class ApiDocUpdate(BaseModel):
    title: str | None = None
    tags: list[str] | None = None
    source: str | None = None
    body: str | None = None
    deleted: bool | None = None


class ApiLinkWrite(BaseModel):
    from_id: str = Field(min_length=1)
    to_id: str = Field(min_length=1)
    rel: str = "relates-to"


def create_app(
    store: SqliteStore | None = None,
    token_getter: TokenGetter | None = None,
) -> FastAPI:
    app = FastAPI(title="kb-mcp admin", version="0.1")

    app.add_middleware(
        CORSMiddleware,
        # Local-first admin console: same-origin SPA plus localhost dev servers only.
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if (STATIC_APP_DIR / "assets").exists():
        app.mount(
            "/app/assets",
            StaticFiles(directory=str(STATIC_APP_DIR / "assets")),
            name="spa_app_assets",
        )
        app.mount(
            "/assets", StaticFiles(directory=str(STATIC_APP_DIR / "assets")), name="spa_assets"
        )

    @app.get("/app/favicon.ico")
    @app.get("/favicon.ico")
    def serve_favicon_ico() -> Any:
        ico_file = STATIC_APP_DIR / "favicon.ico"
        if ico_file.exists():
            return FileResponse(str(ico_file), media_type="image/x-icon")
        return HTMLResponse("", status_code=404)

    @app.get("/app/favicon.svg")
    @app.get("/favicon.svg")
    def serve_favicon_svg() -> Any:
        svg_file = STATIC_APP_DIR / "favicon.svg"
        if svg_file.exists():
            return FileResponse(str(svg_file), media_type="image/svg+xml")
        return HTMLResponse("", status_code=404)

    @app.get("/app/{full_path:path}")
    @app.get("/app")
    def serve_spa(full_path: str = "") -> Any:
        index_file = STATIC_APP_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return HTMLResponse(
            "<h1>SPA not built yet. Run 'cd web && npm run build'</h1>", status_code=404
        )

    app.state.store_path = str((store or create_default_store()).path)

    from kb_mcp_lite.admin.routes_docs import register_doc_routes
    from kb_mcp_lite.admin.routes_meta import register_meta_routes

    register_doc_routes(app)
    register_meta_routes(app)

    # Bearer-token auth for /api/*; skipped entirely when no token is
    # configured (zero-config backward compatibility, local-only mode).
    from kb_mcp_lite.admin._auth import install_auth_middleware, resolve_admin_token

    app.state.admin_auth_enabled = install_auth_middleware(app, token_getter or resolve_admin_token)

    return app


def run_admin(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    store: SqliteStore | None = None,
) -> None:
    import uvicorn

    app = create_app(store=store)
    if not app.state.admin_auth_enabled:
        logger.warning("admin API 无鉴权，仅限本机使用；暴露前请配置 KB_ADMIN_TOKEN")
    uvicorn.run(app, host=host, port=port, log_level="info")
