"""Bearer-token authentication for the admin console.

The admin API (``/api/*``) is protected by a shared secret compared with
``hmac.compare_digest`` (constant-time) against the ``Authorization:
Bearer <token>`` header. The SPA shell itself (``/``, ``/app``, ``/assets/*``)
is always public: it contains no data, and blocking it would prevent the
token prompt from ever loading.

Token resolution priority (see :func:`resolve_admin_token`):

1. ``KB_ADMIN_TOKEN`` environment variable
2. Config file ``[admin] token`` key (via :func:`get_admin_token`)
3. Nothing configured -> auth stays *disabled* (zero-config backward
   compatibility), unless ``KB_ADMIN_TOKEN_GEN=1`` asks for a freshly
   generated token persisted to ``<data_dir>/admin-token`` (mode 0600).
"""

from __future__ import annotations

import hmac
import logging
import os
import secrets
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from kb_mcp_lite.config import get_admin_token, get_data_dir

logger = logging.getLogger("kb_mcp_lite.admin")

_TOKEN_STORAGE_NAME = "admin-token"
_UNAUTHORIZED_BODY = {"error": {"code": 401, "message": "unauthorized"}}

TokenGetter = Callable[[], str | None]


def resolve_admin_token() -> str | None:
    """Resolve the admin bearer token (env -> config file -> optional auto-gen).

    Returns ``None`` when nothing is configured, which keeps the console in
    backward-compatible, unauthenticated local mode.
    """
    token = get_admin_token()
    if token:
        return token
    if os.environ.get("KB_ADMIN_TOKEN_GEN") == "1":
        return generate_admin_token()
    return None


def generate_admin_token() -> str:
    """Generate a random token and persist it to ``<data_dir>/admin-token``.

    The file is written with mode ``0600``; the directory follows
    :func:`kb_mcp_lite.config.get_data_dir` (env/config/XDG resolution).
    """
    token = secrets.token_urlsafe(32)
    kb_home = get_data_dir()
    kb_home.mkdir(parents=True, exist_ok=True)
    path = kb_home / _TOKEN_STORAGE_NAME
    path.write_text(token + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    print(f"Admin token 已写入 {path}")  # noqa: T201 - startup notice, must reach console
    return token


def install_auth_middleware(app: FastAPI, token_getter: TokenGetter) -> bool:
    """Install the bearer-token middleware when a token is configured.

    Only ``/api/*`` paths are intercepted; the SPA shell and static assets
    pass through untouched. Returns ``True`` when the middleware was
    installed, ``False`` when no token is configured (auth disabled).
    """
    token = token_getter()
    if not token:
        return False

    @app.middleware("http")
    async def bearer_auth(request: Request, call_next: Callable) -> JSONResponse | object:
        if request.url.path.startswith("/api"):
            header = request.headers.get("Authorization", "")
            provided = header[7:].strip() if header.startswith("Bearer ") else ""
            if not provided or not hmac.compare_digest(
                provided.encode("utf-8"), token.encode("utf-8")
            ):
                return JSONResponse(status_code=401, content=_UNAUTHORIZED_BODY)
        return await call_next(request)

    logger.info("admin API Bearer Token 鉴权已启用")
    return True
