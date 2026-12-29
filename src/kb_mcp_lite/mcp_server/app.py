"""FastMCP application factory for the kb-mcp server."""

import json
from typing import Any, NoReturn

from kb_mcp_lite import __version__
from kb_mcp_lite.mcp_compat import load_mcp_sdk
from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.errors import _mcp_error, _setup_logging
from kb_mcp_lite.mcp_server.instructions import _SERVER_INSTRUCTIONS
from kb_mcp_lite.store.sqlite import SqliteStore
from kb_mcp_lite.vault import VaultManager


# NOTE: We intentionally do NOT use `from __future__ import annotations` here.
# FastMCP 1.12's Tool.from_function() calls issubclass() on parameter
# annotations at runtime. PEP-563 (postponed annotations) would turn
# every annotation into a string, causing issubclass() to crash with
# "TypeError: issubclass() arg 1 must be a class".

# ---------------------------------------------------------------------------
# Store factory
# ---------------------------------------------------------------------------


def _create_store(vault: str | None = None) -> SqliteStore:
    """Return a :class:`SqliteStore` for the given (or current) vault.

    The DB path is resolved via :class:`VaultManager`.
    """
    mgr = VaultManager()
    db_path = mgr.resolve_path(vault)
    return SqliteStore(db_path)


def _make_server(vault: str | None = None) -> Any:
    """Build and return a FastMCP instance with kb tools registered.

    Args:
        vault: Optional vault name. Defaults to the current active vault.
    """
    try:
        sdk = load_mcp_sdk()
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("mcp package not installed; run: pip install mcp") from e

    if sdk.is_v2:
        # 2.x takes serverInfo.version as a first-class constructor param.
        mcp = sdk.server_cls("kb-mcp", version=__version__, instructions=_SERVER_INSTRUCTIONS)
    else:
        mcp = sdk.server_cls("kb-mcp", instructions=_SERVER_INSTRUCTIONS)
        # Left unset, serverInfo reports the *mcp SDK's* own package version,
        # not this server's (read at connection time, so setting it here works).
        mcp._mcp_server.version = __version__
    store = _create_store(vault)
    logger = _setup_logging()

    def _raise_tool_error(exc: Exception, tool: str) -> NoReturn:
        """Raise the mapped kb exception as a machine-readable tool error.

        Both SDK majors flatten raised exceptions into isError text of the
        form ``Error executing tool X: <message>``, so the mapped JSON-RPC
        code travels as a JSON payload inside the message; clients parse
        from the first ``{``. The exception *type* matters on 2.x: only
        ``ToolError`` keeps its message; anything else (e.g. RuntimeError)
        is reduced to ``Error executing tool X`` with the payload swallowed
        (see docs/spike-mcp-2x-migration.md). Returning CallToolResult is
        not portable: with pydantic >=2.14 FastMCP builds an output model
        even for ``-> Any`` tools and validating the error result's empty
        structuredContent fails.
        """
        code, msg = _mcp_error(exc)
        logger.exception("%s failed: %s", tool, msg)
        raise sdk.tool_error_cls(
            json.dumps(
                {"error": {"code": code, "message": msg}},
                ensure_ascii=False,
            )
        )

    ctx = ToolContext(store=store, logger=logger, raise_tool_error=_raise_tool_error)

    register_search(mcp, ctx)
    register_write(mcp, ctx)
    register_graph(mcp, ctx)
    register_meta(mcp, ctx)
    register_resources(mcp, ctx)
    register_prompts(mcp, ctx)

    return mcp


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def run(vault: str | None = None) -> None:
    """Start the MCP server on stdio.

    Args:
        vault: Optional vault name. Defaults to the current active vault.

    Called by ``kb serve`` CLI command.

    Uses :meth:`FastMCP.run` (sync, anyio-backed) rather than the async
    ``run_stdio_async`` + ``asyncio.run`` pair — the latter raises
    ``ValueError: I/O operation on closed file`` when stdin sees EOF
    before the asyncio loop is fully scheduled. ``anyio.run`` handles
    stdin/stdout lifecycle more gracefully under subprocess stdio.
    """
    mcp = _make_server(vault)
    mcp.run(transport="stdio")


# --- Tool registration modules ---------------------------------------------
# Kept at the bottom on purpose: the tools modules do
# ``from kb_mcp_lite.mcp_server.app import _create_store``, so this module
# must be fully executed before they are imported (E402 intentionally
# tolerated for this single block).

from kb_mcp_lite.mcp_server.tools.graph import register_graph
from kb_mcp_lite.mcp_server.tools.meta import register_meta
from kb_mcp_lite.mcp_server.tools.prompts import register_prompts
from kb_mcp_lite.mcp_server.tools.resources import register_resources
from kb_mcp_lite.mcp_server.tools.search import register_search
from kb_mcp_lite.mcp_server.tools.write import register_write
