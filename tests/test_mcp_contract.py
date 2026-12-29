"""Contract tests for the MCP server's public surface."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import pytest

from kb_mcp_lite.mcp_server import _DOC_TEMPLATES, _HELP_DOCS, KbSearchInput
from kb_mcp_lite.schema import default_registry


def test_semantic_mode_is_accepted_by_input_model() -> None:
    """The MCP input model allows explicit semantic search."""
    inp = KbSearchInput(query="kb", mode="semantic")
    assert inp.mode == "semantic"


def test_every_builtin_type_has_a_new_doc_template() -> None:
    """Prompt templates cannot drift from the schema type registry."""
    builtin_types = set(default_registry.known_types())
    assert builtin_types <= set(_DOC_TEMPLATES)


def test_help_whitelist_contains_no_path_separators() -> None:
    """Help resource names must stay safe to join as filenames."""
    assert all("/" not in name and "\\" not in name for name in _HELP_DOCS)


# ---------------------------------------------------------------------------
# Tool-surface snapshot: locks the public MCP contract so structural
# refactors (e.g. splitting mcp_server.py) cannot drift it silently.
# Only SDK-stable fields enter the golden file: name, exact description
# text, and the property/required key sets of the input schema (not
# pydantic "title"/"$defs" decorations, which vary across SDK majors).
# Regenerate with: KB_REGEN_SNAPSHOT=1 pytest tests/test_mcp_contract.py
# ---------------------------------------------------------------------------


def _snapshot_surface(server: object) -> list[dict]:  # type: ignore[type-arg]
    tools = asyncio.run(server.list_tools())  # type: ignore[attr-defined]
    return sorted(
        (
            {
                # SDK 1.x names this field inputSchema, 2.x input_schema.
                "name": t.name,
                "description": t.description,
                "properties": sorted(
                    (getattr(t, "inputSchema", None) or getattr(t, "input_schema", {}))
                    .get("properties", {})
                    .keys()
                ),
                "required": sorted(
                    (getattr(t, "inputSchema", None) or getattr(t, "input_schema", {})).get(
                        "required", []
                    )
                ),
            }
            for t in tools
        ),
        key=lambda item: item["name"],
    )


def test_tool_surface_snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """27 tools with byte-identical descriptions and stable input schemas."""
    golden_path = Path(__file__).parent / "mcp_contract_snapshot.json"
    monkeypatch.setenv("KB_MCP_HOME", str(tmp_path))
    from kb_mcp_lite.mcp_server import _make_server

    surface = _snapshot_surface(_make_server(None))

    if os.environ.get("KB_REGEN_SNAPSHOT"):
        golden_path.write_text(
            json.dumps(surface, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        pytest.skip("snapshot regenerated")

    assert golden_path.exists(), (
        "golden snapshot missing; run KB_REGEN_SNAPSHOT=1 "
        "pytest tests/test_mcp_contract.py to create it"
    )
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    assert surface == golden, (
        "MCP tool surface drifted from tests/mcp_contract_snapshot.json — "
        "if the change is intentional, regenerate with KB_REGEN_SNAPSHOT=1"
    )
