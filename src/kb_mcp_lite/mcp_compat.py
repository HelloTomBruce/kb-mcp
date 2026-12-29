"""Single isolation point for the MCP SDK binding.

MCP SDK 2.x renamed FastMCP to ``MCPServer`` (``mcp.server.mcpserver``),
changed tool-error semantics — a deliberately raised ``ToolError`` reaches
the model as ``isError`` text while *any other* exception type is flattened
to ``Error executing tool X`` with its original message swallowed — and made
``serverInfo.version`` a constructor parameter instead of the private
``mcp._mcp_server.version`` attribute.

Everything that touches the SDK must go through this module: no other file
in ``kb_mcp_lite`` may ``import mcp`` (enforced by
``tests/test_mcp_compat.py``). Migration evidence lives in
``docs/spike-mcp-2x-migration.md``; the project served 1.x only
(``mcp>=1.0,<2``) until that spike showed the surface is small.
"""

from __future__ import annotations

import importlib
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _package_version

__all__ = ["SdkBinding", "load_mcp_sdk"]


class SdkBinding:
    """The minimal SDK surface the rest of the server is allowed to use."""

    __slots__ = ("server_cls", "sdk_version", "tool_error_cls")

    def __init__(self, server_cls: type, sdk_version: str, tool_error_cls: type) -> None:
        self.server_cls = server_cls
        self.sdk_version = sdk_version
        self.tool_error_cls = tool_error_cls

    @property
    def is_v2(self) -> bool:
        return self.sdk_version.startswith("2.")


def load_mcp_sdk() -> SdkBinding:
    """Load the best available MCP SDK major and describe how to drive it.

    2.x is preferred; 1.x remains fully supported. ``tool_error_cls`` is
    the exception class a tool must raise so its message text survives to
    the model on *both* majors (see the module docstring for why raising
    a bare ``RuntimeError`` is not portable under 2.x).
    """
    try:
        # importlib keeps these bindings invisible to static analysis: the
        # two SDK majors disagree about which modules exist, so static
        # imports would need mutually-exclusive type: ignore comments
        # depending on whichever major happens to be installed.
        server_cls = importlib.import_module("mcp.server.mcpserver").MCPServer

        return SdkBinding(server_cls, _sdk_version(), _v2_tool_error())
    except ImportError:
        server_cls = importlib.import_module("mcp.server.fastmcp").FastMCP

        return SdkBinding(server_cls, _sdk_version(), _v1_tool_error())


def _v2_tool_error() -> type:
    """``ToolError`` under 2.x; re-exported location varies by minor."""
    base = importlib.import_module("mcp.server.mcpserver")
    try:
        return base.ToolError
    except AttributeError:  # pragma: no cover - older 2.x minors
        tools_base = importlib.import_module("mcp.server.mcpserver.tools.base")
        return tools_base.ToolError


def _v1_tool_error() -> type:
    """1.x flattens *any* raised exception into isError text, so
    ``RuntimeError`` (the historical choice) is portable there. Prefer the
    real ``ToolError`` when the installed 1.x provides one, for symmetry.
    """
    try:
        exceptions = importlib.import_module("mcp.server.fastmcp.exceptions")
        return exceptions.ToolError
    except ImportError:  # pragma: no cover - early 1.x minors
        return RuntimeError


def _sdk_version() -> str:
    try:
        return _package_version("mcp")
    except PackageNotFoundError:  # pragma: no cover - unpackaged dev runs
        return "unknown"
