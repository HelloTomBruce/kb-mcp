"""Shared per-server context passed to MCP registration modules.

The original single-module server captured these objects as closures inside
``_make_server``; the package layout carries them explicitly instead.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import NoReturn

from kb_mcp_lite.store.sqlite import SqliteStore


@dataclass
class ToolContext:
    """Store, logger and error mapper shared by every registered entity."""

    store: SqliteStore
    logger: logging.Logger
    raise_tool_error: Callable[[Exception, str], NoReturn]
