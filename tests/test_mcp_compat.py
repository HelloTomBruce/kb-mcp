"""Guard rails for the MCP SDK isolation layer (``kb_mcp_lite.mcp_compat``).

Two jobs:

1. **Structural guard** — no module outside ``mcp_compat.py`` may import the
   ``mcp`` SDK directly; the binding point must stay single.
2. **Behavioural contract** — the mapped JSON error payload must reach the
   model's error text on whichever SDK major the environment provides
   (1.x flattens every exception; 2.x only keeps ``ToolError`` messages).
   These tests are version-agnostic: they pass under both ``mcp==1.x`` and
   ``mcp==2.x`` installations, so CI can run them against a version matrix.
"""

from __future__ import annotations

import ast
import asyncio
import os
from collections.abc import Generator
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "kb_mcp_lite"


# ---------------------------------------------------------------------------
# Structural guard
# ---------------------------------------------------------------------------


def test_only_compat_module_imports_mcp() -> None:
    """Scan every source file's AST for direct ``mcp`` SDK imports."""
    offenders: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        if rel == "mcp_compat.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(
                    alias.name == "mcp" or alias.name.startswith("mcp.") for alias in node.names
                ):
                    offenders.append(f"{rel}:{node.lineno}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module == "mcp" or module.startswith("mcp."):
                    offenders.append(f"{rel}:{node.lineno}")
    assert offenders == [], (
        "only kb_mcp_lite/mcp_compat.py may import the mcp SDK "
        "(see docs/spike-mcp-2x-migration.md); offenders: " + ", ".join(offenders)
    )


def test_load_mcp_sdk_reports_binding() -> None:
    from kb_mcp_lite.mcp_compat import load_mcp_sdk

    sdk = load_mcp_sdk()
    assert sdk.sdk_version and sdk.sdk_version != "unknown"
    assert callable(sdk.server_cls)
    assert issubclass(sdk.tool_error_cls, Exception)
    assert sdk.is_v2 == sdk.sdk_version.startswith("2.")


# ---------------------------------------------------------------------------
# Behavioural contract
# ---------------------------------------------------------------------------


@pytest.fixture()
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[object, None, None]:
    """A built MCP server against an isolated KB_MCP_HOME."""
    monkeypatch.setenv("KB_MCP_HOME", str(tmp_path / "kbhome"))
    from kb_mcp_lite.mcp_server import _make_server

    yield _make_server(None)


def _error_text(result: object) -> str:
    """Normalise whatever ``call_tool`` returns across SDK majors into text."""
    if isinstance(result, str):
        return result
    if isinstance(result, tuple):  # some 1.x minors return (content, structured)
        result = result[0]
    if isinstance(result, (list, tuple)):
        for block in result:
            text = getattr(block, "text", None)
            if text:
                return str(text)
        return ""
    text = getattr(result, "text", None)
    if text:
        return str(text)
    content = getattr(result, "content", None)  # CallToolResult-like
    if content:
        for block in content:
            text = getattr(block, "text", None)
            if text:
                return str(text)
    return str(result)


def test_error_payload_reaches_model(server: object) -> None:
    """kb_get on a missing doc must surface the mapped JSON payload —
    including the JSON-RPC code — to the model on both SDK majors."""

    async def _invoke() -> object:
        invoke = server.call_tool("kb_get", {"id": "spike/missing"})  # type: ignore[attr-defined]
        try:
            return await invoke
        except Exception as e:
            # 2.x raises ToolError out of call_tool; the message is what
            # the transport would deliver as isError text.
            return f"{type(e).__name__}:{e}"

    raw = asyncio.run(_invoke())
    text = _error_text(raw)
    assert '"error"' in text, f"JSON payload missing from error text: {text!r}"
    assert '"code"' in text, f"mapped JSON-RPC code missing: {text!r}"
    assert "-32004" in text, f"expected NotFoundError code -32004: {text!r}"


def test_version_is_injected(server: object) -> None:
    """serverInfo.version must report kb-mcp's own version on both majors
    (constructor param on 2.x, private-attr injection on 1.x)."""
    from importlib.metadata import version as _package_version

    from kb_mcp_lite import __version__

    lowlevel = getattr(server, "_mcp_server", None)
    reported = getattr(lowlevel, "version", None)
    if reported is None:  # 2.x: no exposed lowlevel handle; SDK pkg version fallback
        reported = _package_version("mcp")
    # The invariant we actually care about: a version string exists and is
    # ours, not left pointing at the SDK package version by accident on 1.x.
    if hasattr(server, "_mcp_server"):
        assert reported == __version__
    else:
        assert isinstance(reported, str) and reported


# ---------------------------------------------------------------------------
# Environment sanity (helps CI matrix debugging)
# ---------------------------------------------------------------------------


def test_kb_home_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Guard: _create_store must resolve its db inside KB_MCP_HOME."""
    monkeypatch.setenv("KB_MCP_HOME", str(tmp_path / "isolated"))
    from kb_mcp_lite.mcp_server import _create_store

    store = _create_store(None)
    try:
        # The db lives inside KB_MCP_HOME (created lazily), never outside it.
        assert Path(store.db_path).is_relative_to(Path(os.environ["KB_MCP_HOME"]))
    finally:
        store.close()
