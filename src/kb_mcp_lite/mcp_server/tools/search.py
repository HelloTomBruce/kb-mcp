"""Retrieval-domain MCP tools (kb_search, kb_get, kb_list, kb_history,
kb_diff, kb_similar, kb_duplicates)."""

from typing import Any

from pydantic import ValidationError as PydanticValidationError

from kb_mcp_lite.mcp_server.app import _create_store
from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.models import (
    KbDiffInput,
    KbDuplicatesInput,
    KbGetInput,
    KbHistoryInput,
    KbListInput,
    KbSearchInput,
    KbSimilarInput,
)
from kb_mcp_lite.schema import (
    DuplicateError,
    IntegrityError,
    NotFoundError,
    SearchHit,
    ValidationError,
)
from kb_mcp_lite.store.sqlite import SqliteStore
from kb_mcp_lite.vault import VaultError, VaultManager


def register_search(mcp: Any, ctx: ToolContext) -> None:
    """Register the retrieval-domain tools on ``mcp``."""

    # ---- kb_search --------------------------------------------------------

    @mcp.tool()
    def kb_search(
        query: str,
        type: str | None = None,
        tags: list[str] | None = None,
        limit: int = 10,
        mode: str = "hybrid",
        rrf_k: int = 60,
        rerank: bool = False,
        vault: str | None = None,
    ) -> Any:
        """Full-text search the knowledge base across current or specified vault(s).

        Args:
            query: Search query (non-empty).
            type: Restrict to a document type (optional).
            tags: Restrict to documents carrying all listed tags (AND, optional).
            limit: Max results 1..100 (default 10).
            mode: Scoring mode — 'lexical' (exact BM25), 'fuzzy'
                (trigram BM25, tolerates typos), 'hybrid' (default,
                reciprocal-rank fusion of lexical+fuzzy+semantic),
                'rrf' (same as hybrid), or 'semantic' (vectors).
            rrf_k: RRF constant (default 60). Lower = more weight on
                top ranks. Only used in hybrid/rrf mode.
            rerank: Apply Cross-Encoder reranking to rescale and re-order top results.
            vault: Target vault name, or '*' to search across all registered vaults.

        Returns:
            List of hit dicts: {id, title, type, snippet, score, vault}.
        """
        try:
            inp = KbSearchInput(
                query=query,
                type=type,
                tags=tags,
                limit=limit,
                mode=mode,
                rrf_k=rrf_k,
                rerank=rerank,
                vault=vault,
            )
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_search")

        ctx.logger.info(
            "kb_search query=%r type=%r tags=%r limit=%d mode=%r rrf_k=%d rerank=%s vault=%r",
            inp.query,
            inp.type,
            inp.tags,
            inp.limit,
            inp.mode,
            inp.rrf_k,
            inp.rerank,
            inp.vault,
        )
        try:
            mgr = VaultManager()
            if inp.vault == "*":
                # Search across all registered vaults
                all_hits: list[dict[str, Any]] = []
                for vinfo in mgr.list_vaults():
                    v_store = SqliteStore(mgr.resolve_path(vinfo.name))
                    try:
                        v_hits = v_store.search(
                            query=inp.query,
                            type=inp.type,
                            tags=inp.tags,
                            limit=inp.limit,
                            mode=inp.mode,
                            rrf_k=inp.rrf_k,
                            rerank=inp.rerank,
                        )
                        for h in v_hits:
                            all_hits.append(
                                {
                                    "id": h.doc.id,
                                    "title": h.doc.title,
                                    "type": h.doc.type,
                                    "snippet": h.snippet,
                                    "score": h.score,
                                    "vault": vinfo.name,
                                }
                            )
                    finally:
                        v_store.close()
                is_lexical_or_fuzzy = inp.mode in ("lexical", "fuzzy") and not inp.rerank
                all_hits.sort(key=lambda x: x["score"], reverse=(not is_lexical_or_fuzzy))
                return {
                    "hits": all_hits[: inp.limit],
                    "count": min(len(all_hits), inp.limit),
                }

            target_store = _create_store(inp.vault) if inp.vault else ctx.store
            try:
                hits: list[SearchHit] = target_store.search(
                    query=inp.query,
                    type=inp.type,
                    tags=inp.tags,
                    limit=inp.limit,
                    mode=inp.mode,
                    rrf_k=inp.rrf_k,
                    rerank=inp.rerank,
                )
                v_name = inp.vault or mgr.get_current()
                return {
                    "hits": [
                        {
                            "id": h.doc.id,
                            "title": h.doc.title,
                            "type": h.doc.type,
                            "snippet": h.snippet,
                            "score": h.score,
                            "vault": v_name,
                        }
                        for h in hits
                    ],
                    "count": len(hits),
                }
            finally:
                if inp.vault:
                    target_store.close()
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError, VaultError) as e:
            return ctx.raise_tool_error(e, "kb_search")

    # ---- kb_get -----------------------------------------------------------

    @mcp.tool()
    def kb_get(
        id: str,
        section: str | None = None,
        vault: str | None = None,
    ) -> Any:
        """Fetch a document by id, with optional section-level extraction and vault selection.

        Args:
            id: Document id (slug, e.g. "proj/kb-mcp").
            section: Optional heading name to extract just that specific section
                (reduces token consumption for large docs).
            vault: Optional vault name to fetch from.

        Returns:
            Full document dict (all fields) or sliced section result.
        """
        try:
            inp = KbGetInput(id=id, section=section, vault=vault)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_get")

        ctx.logger.info("kb_get id=%r section=%r vault=%r", inp.id, inp.section, inp.vault)
        try:
            target_store = _create_store(inp.vault) if inp.vault else ctx.store
            try:
                doc = target_store.get(inp.id)
                dumped = doc.model_dump(mode="json")
                if inp.section:
                    section_content = doc.get_section(inp.section)
                    if section_content is None:
                        available = list(doc.extract_sections().keys())
                        dumped["section_found"] = False
                        dumped["available_sections"] = [s for s in available if s]
                        dumped["section_error"] = f"Section {inp.section!r} not found."
                    else:
                        dumped["section_found"] = True
                        dumped["section_name"] = inp.section
                        dumped["body"] = section_content
                return dumped
            finally:
                if inp.vault:
                    target_store.close()
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError, VaultError) as e:
            return ctx.raise_tool_error(e, "kb_get")

    # ---- kb_list ----------------------------------------------------------

    @mcp.tool()
    def kb_list(
        type: str | None = None,
        tags: list[str] | None = None,
        limit: int = 100,
        offset: int = 0,
        include_deleted: bool = False,
        vault: str | None = None,
    ) -> Any:
        """List documents, sorted by ``updated_at`` DESC.

        Args:
            type: Restrict to a document type (optional).
            tags: Restrict to documents carrying all listed tags (AND, optional).
            limit: Max results 1..1000 (default 100).
            offset: Skip this many results before returning (pagination).
            include_deleted: Include soft-deleted documents (default false).
            vault: Optional vault name to list from.

        Returns:
            List of document summaries: {id, title, type, tags, updated_at}.
        """
        try:
            inp = KbListInput(
                type=type,
                tags=tags,
                limit=limit,
                offset=offset,
                include_deleted=include_deleted,
                vault=vault,
            )
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_list")

        ctx.logger.info(
            "kb_list type=%r tags=%r limit=%d offset=%d include_deleted=%s vault=%r",
            inp.type,
            inp.tags,
            inp.limit,
            inp.offset,
            inp.include_deleted,
            inp.vault,
        )
        try:
            target_store = _create_store(inp.vault) if inp.vault else ctx.store
            try:
                docs = target_store.list(
                    type=inp.type,
                    tags=inp.tags,
                    limit=inp.limit,
                    offset=inp.offset,
                    include_deleted=inp.include_deleted,
                )
                return {
                    "documents": [
                        {
                            "id": d.id,
                            "type": d.type,
                            "title": d.title,
                            "tags": d.tags,
                            "updated_at": d.updated_at.isoformat(),
                        }
                        for d in docs
                    ],
                    "count": len(docs),
                }
            finally:
                if inp.vault:
                    target_store.close()
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError, VaultError) as e:
            return ctx.raise_tool_error(e, "kb_list")

    @mcp.tool()
    def kb_history(id: str, limit: int = 50) -> Any:
        """View the version history of a document.

        Args:
            id: Document id.
            limit: Max versions to return (default 50, max 500).

        Returns:
            List of version entries: {version_id, action, created_at, ...}.
        """
        try:
            inp = KbHistoryInput(id=id, limit=limit)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_history")

        ctx.logger.info("kb_history id=%r limit=%d", inp.id, inp.limit)
        try:
            history = ctx.store.document_history(inp.id, limit=inp.limit)
            return {"history": history, "count": len(history)}
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_history")

    @mcp.tool()
    def kb_diff(id: str, version_a: int, version_b: int) -> Any:
        """Compare two document versions and return field-level differences.

        Args:
            id: Document id.
            version_a: First version id.
            version_b: Second version id.

        Returns:
            {added, removed, changed} describing the diff from A to B.
        """
        try:
            inp = KbDiffInput(id=id, version_a=version_a, version_b=version_b)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_diff")

        ctx.logger.info("kb_diff id=%r a=%d b=%d", inp.id, inp.version_a, inp.version_b)
        try:
            result = ctx.store.diff(inp.id, inp.version_a, inp.version_b)
            return result
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_diff")

    # ---- kb_similar -------------------------------------------------------

    @mcp.tool()
    def kb_similar(id: str, limit: int = 10) -> Any:
        """Find documents most similar to a document by embedding distance.

        Args:
            id: Document id.
            limit: Max results 1..100 (default 10).

        Returns:
            {id, results: [{id, title, type, distance}], count}.
        """
        try:
            inp = KbSimilarInput(id=id, limit=limit)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_similar")

        ctx.logger.info("kb_similar id=%r limit=%d", inp.id, inp.limit)
        try:
            similar = ctx.store.similar_docs(inp.id, limit=inp.limit)
            return {
                "id": inp.id,
                "results": [
                    {
                        "id": doc.id,
                        "title": doc.title,
                        "type": doc.type,
                        "distance": distance,
                    }
                    for doc, distance in similar
                ],
                "count": len(similar),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_similar")

    # ---- kb_duplicates ----------------------------------------------------

    @mcp.tool()
    def kb_duplicates(threshold: float = 0.15, limit: int = 50) -> Any:
        """Scan active documents for near-duplicate pairs.

        Args:
            threshold: Cosine-distance cutoff (default 0.15; lower is more
                similar).
            limit: Max pairs 1..500 (default 50).

        Returns:
            {pairs: [{id_a, id_b, distance}], count}.
        """
        try:
            inp = KbDuplicatesInput(threshold=threshold, limit=limit)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_duplicates")

        ctx.logger.info("kb_duplicates threshold=%r limit=%d", inp.threshold, inp.limit)
        try:
            pairs = ctx.store.find_duplicates(threshold=inp.threshold, limit=inp.limit)
            return {
                "pairs": [
                    {"id_a": id_a, "id_b": id_b, "distance": distance}
                    for id_a, id_b, distance in pairs
                ],
                "count": len(pairs),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_duplicates")
