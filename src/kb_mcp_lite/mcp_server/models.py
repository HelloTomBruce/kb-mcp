"""Pydantic input models for MCP tool arguments."""

from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Pydantic input models (architecture.md § 4.4)
# ---------------------------------------------------------------------------


class KbSearchInput(BaseModel):
    query: str = Field(min_length=1)
    type: str | None = None
    tags: list[str] | None = None
    limit: int = Field(default=10, ge=1, le=100)
    mode: str = Field(default="hybrid", pattern="^(lexical|fuzzy|semantic|hybrid|rrf)$")
    rrf_k: int = Field(default=60, ge=1, le=200)
    rerank: bool = Field(default=False, description="Apply Cross-Encoder reranking")
    vault: str | None = Field(default=None, description="Target vault name or '*' for all vaults")


class KbGetInput(BaseModel):
    id: str = Field(min_length=1)
    section: str | None = Field(
        default=None, description="Optional heading / section to extract from body"
    )
    vault: str | None = Field(default=None, description="Optional target vault name")


class KbAddInput(BaseModel):
    type: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=512)
    body: str = Field(default="", max_length=1_000_000)
    tags: list[str] | None = None
    aliases: list[str] | None = None
    metadata: dict[str, Any] | None = None
    source: str | None = None


class KbLinkInput(BaseModel):
    from_id: str = Field(min_length=1)
    to_id: str = Field(min_length=1)
    rel: str = Field(default="relates-to", min_length=1, max_length=64)


class KbListInput(BaseModel):
    type: str | None = None
    tags: list[str] | None = None
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)
    include_deleted: bool = False
    vault: str | None = Field(default=None, description="Optional target vault name")


class KbUpdateInput(BaseModel):
    id: str = Field(min_length=1)
    title: str | None = Field(default=None, min_length=1, max_length=512)
    body: str | None = Field(default=None, max_length=1_000_000)
    tags: list[str] | None = None
    aliases: list[str] | None = None
    metadata: dict[str, Any] | None = None
    source: str | None = None


class KbDeleteInput(BaseModel):
    id: str = Field(min_length=1)


class KbUnlinkInput(BaseModel):
    from_id: str = Field(min_length=1)
    to_id: str = Field(min_length=1)
    rel: str | None = Field(default=None, min_length=1, max_length=64)


class KbSimilarInput(BaseModel):
    id: str = Field(min_length=1)
    limit: int = Field(default=10, ge=1, le=100)


class KbDuplicatesInput(BaseModel):
    threshold: float = Field(default=0.15, ge=0.0, le=2.0)
    limit: int = Field(default=50, ge=1, le=500)


class KbDiffCheckInput(BaseModel):
    cwd: str | None = Field(default=None, description="Optional repository working directory")
    vault: str | None = Field(default=None, description="Optional target vault name")


class KbGraphQueryInput(BaseModel):
    start_id: str = Field(min_length=1)
    target_id: str | None = Field(
        default=None, description="Optional target id to find shortest path to"
    )
    rel: str | None = Field(default=None, description="Filter by relation type")
    direction: str = Field(default="outbound", pattern="^(outbound|inbound|both)$")
    doc_type: str | None = Field(default=None, description="Filter reached documents by type")
    max_depth: int = Field(default=2, ge=1, le=5)
    vault: str | None = Field(default=None, description="Optional target vault name")


class KbImpactInput(BaseModel):
    doc_id: str = Field(min_length=1)
    max_depth: int = Field(default=3, ge=1, le=5)
    max_results: int = Field(default=50, ge=1, le=200)


class KbDecisionChainInput(BaseModel):
    decision_id: str = Field(min_length=1)


class KbRelSpecInput(BaseModel):
    rel_name: str | None = Field(default=None, description="Relation name; omit to list all")


class KbExpandInput(BaseModel):
    doc_id: str = Field(min_length=1)
    depth: int = Field(default=1, ge=1, le=3)
    max_neighbors: int = Field(default=10, ge=1, le=50)


class KbHistoryInput(BaseModel):
    id: str = Field(min_length=1)
    limit: int = Field(default=50, ge=1, le=500)


class KbRestoreInput(BaseModel):
    id: str = Field(min_length=1)
    version: int | None = None


class KbDiffInput(BaseModel):
    id: str = Field(min_length=1)
    version_a: int
    version_b: int
