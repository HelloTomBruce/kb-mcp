"""Graph-domain MCP tools (kb_query_relations, kb_impact, kb_decision_chain,
kb_rel_spec, kb_expand)."""

from typing import Any

from pydantic import ValidationError as PydanticValidationError

from kb_mcp_lite.mcp_server.app import _create_store
from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.models import (
    KbDecisionChainInput,
    KbExpandInput,
    KbGraphQueryInput,
    KbImpactInput,
    KbRelSpecInput,
)
from kb_mcp_lite.schema import DuplicateError, IntegrityError, NotFoundError, ValidationError
from kb_mcp_lite.vault import VaultError


def register_graph(mcp: Any, ctx: ToolContext) -> None:
    """Register the graph-domain tools on ``mcp``."""

    # ---- kb_query_relations -----------------------------------------------

    @mcp.tool()
    def kb_query_relations(
        start_id: str,
        target_id: str | None = None,
        rel: str | None = None,
        direction: str = "outbound",
        doc_type: str | None = None,
        max_depth: int = 2,
        vault: str | None = None,
    ) -> Any:
        """Query multi-hop relations or find paths between documents in the knowledge graph.

        Args:
            start_id: Starting document id.
            target_id: If provided, finds shortest directed path from start_id to target_id.
            rel: Filter edges by relationship name (e.g. 'depends-on', 'governs').
            direction: Traversal direction — 'outbound' (default), 'inbound', or 'both'.
            doc_type: Restrict reached nodes to a specific document type.
            max_depth: Maximum hops to traverse (1..5, default 2).
            vault: Optional vault name.

        Returns:
            {path: [...]} when target_id is set, or {results: [{id, type, title, rel, hop, via}], count: N}.
        """
        from kb_mcp_lite.graph_query import GraphQueryEngine

        try:
            inp = KbGraphQueryInput(
                start_id=start_id,
                target_id=target_id,
                rel=rel,
                direction=direction,
                doc_type=doc_type,
                max_depth=max_depth,
                vault=vault,
            )
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_query_relations")

        ctx.logger.info(
            "kb_query_relations start=%r target=%r rel=%r dir=%r type=%r depth=%d",
            inp.start_id,
            inp.target_id,
            inp.rel,
            inp.direction,
            inp.doc_type,
            inp.max_depth,
        )
        try:
            target_store = _create_store(inp.vault) if inp.vault else ctx.store
            try:
                engine = GraphQueryEngine(target_store)
                if inp.target_id:
                    path = engine.find_path(inp.start_id, inp.target_id, max_depth=inp.max_depth)
                    return {
                        "start_id": inp.start_id,
                        "target_id": inp.target_id,
                        "found": path is not None,
                        "path": path or [],
                    }

                results = engine.query_relations(
                    start_id=inp.start_id,
                    rel=inp.rel,
                    direction=inp.direction,
                    doc_type=inp.doc_type,
                    max_depth=inp.max_depth,
                )
                return {
                    "start_id": inp.start_id,
                    "results": results,
                    "count": len(results),
                }
            finally:
                if inp.vault:
                    target_store.close()
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError, VaultError) as e:
            return ctx.raise_tool_error(e, "kb_query_relations")

    # ---- kb_impact (v0.8 特性 #6) ------------------------------------------

    @mcp.tool()
    def kb_impact(
        doc_id: str,
        max_depth: int = 3,
        max_results: int = 50,
    ) -> Any:
        """Impact analysis: find all documents influenced by the given document.

        Traverses influence edges (governs, depends-on, supersedes, blocks)
        outward from doc_id up to max_depth hops.

        Args:
            doc_id: Root document id to analyze impact from.
            max_depth: Maximum traversal hops (1-5, default 3).
            max_results: Maximum results to return (1-200, default 50).

        Returns:
            List of impact nodes: {id, title, type, distance, via, rel, path}.
        """
        try:
            inp = KbImpactInput(doc_id=doc_id, max_depth=max_depth, max_results=max_results)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_impact")
        ctx.logger.info("kb_impact doc_id=%r max_depth=%d", inp.doc_id, inp.max_depth)
        try:
            from kb_mcp_lite.relations import ImpactAnalyzer

            analyzer = ImpactAnalyzer(ctx.store)
            nodes = analyzer.analyze(
                root_id=inp.doc_id,
                max_depth=inp.max_depth,
                max_results=inp.max_results,
            )
            return {
                "root_id": inp.doc_id,
                "results": [
                    {
                        "id": n.doc.id,
                        "title": n.doc.title,
                        "type": n.doc.type,
                        "distance": n.distance,
                        "via": n.via,
                        "rel": n.rel,
                        "path": n.path,
                    }
                    for n in nodes
                ],
                "count": len(nodes),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_impact")

    # ---- kb_decision_chain (v0.8 特性 #6) ----------------------------------

    @mcp.tool()
    def kb_decision_chain(
        decision_id: str,
    ) -> Any:
        """Trace the supersession chain for a decision document.

        Follows supersedes / superseded-by edges to build the decision
        evolution chain (e.g. v0.1-dec → v0.2-dec → v0.3-dec).

        Args:
            decision_id: The decision document id to trace from.

        Returns:
            {decision_id, chain: [doc_id, ...], count}.
        """
        try:
            inp = KbDecisionChainInput(decision_id=decision_id)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_decision_chain")
        ctx.logger.info("kb_decision_chain decision_id=%r", inp.decision_id)
        try:
            from kb_mcp_lite.relations import supersession_chain

            chain = supersession_chain(ctx.store, inp.decision_id)
            return {
                "decision_id": inp.decision_id,
                "chain": chain,
                "count": len(chain),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_decision_chain")

    # ---- kb_rel_spec (v0.8 特性 #6) ----------------------------------------

    @mcp.tool()
    def kb_rel_spec(
        rel_name: str | None = None,
    ) -> Any:
        """List standard relation types or show details for a specific relation.

        Args:
            rel_name: Optional relation name to inspect. Omit to list all.

        Returns:
            If rel_name given: the RelationSpec dict.
            If omitted: list of all standard relations.
        """
        try:
            inp = KbRelSpecInput(rel_name=rel_name)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_rel_spec")
        ctx.logger.info("kb_rel_spec rel_name=%r", inp.rel_name)
        try:
            from kb_mcp_lite.relations import STANDARD_RELATIONS, get_relation_spec

            if inp.rel_name:
                spec = get_relation_spec(inp.rel_name)
                if spec is None:
                    return {"error": f"unknown relation: {inp.rel_name!r}"}
                return {
                    "name": spec.name,
                    "forward_label": spec.forward_label,
                    "backward_label": spec.backward_label,
                    "default_direction": spec.default_direction,
                    "traversal_cost": spec.traversal_cost,
                    "is_influence": spec.is_influence,
                    "is_supersession": spec.is_supersession,
                    "description": spec.description,
                }
            else:
                return {
                    "relations": [
                        {
                            "name": s.name,
                            "forward_label": s.forward_label,
                            "is_influence": s.is_influence,
                            "is_supersession": s.is_supersession,
                            "description": s.description,
                        }
                        for s in STANDARD_RELATIONS.values()
                    ],
                    "count": len(STANDARD_RELATIONS),
                }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_rel_spec")

    # ---- kb_expand (v0.8 特性 #5) ------------------------------------------

    @mcp.tool()
    def kb_expand(
        doc_id: str,
        depth: int = 1,
        max_neighbors: int = 10,
    ) -> Any:
        """Graph expansion: return 1-hop neighbors of a document.

        Args:
            doc_id: Document id to expand from.
            depth: Hop depth (v0.8 fixed to 1).
            max_neighbors: Max neighbors to return (default 10).

        Returns:
            {doc_id, neighbors: [{id, title, type, rel, direction}], count}.
        """
        try:
            inp = KbExpandInput(doc_id=doc_id, depth=depth, max_neighbors=max_neighbors)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_expand")
        ctx.logger.info("kb_expand doc_id=%r depth=%d", inp.doc_id, inp.depth)
        try:
            # Verify doc exists
            ctx.store.get(inp.doc_id)

            # Outbound
            out_links = ctx.store.outgoing_links(inp.doc_id)
            # Inbound
            in_links = ctx.store.incoming_links(inp.doc_id)

            neighbors = []
            seen = set()
            for lnk in out_links:
                if lnk.to_id not in seen:
                    seen.add(lnk.to_id)
                    try:
                        doc = ctx.store.get(lnk.to_id)
                        neighbors.append(
                            {
                                "id": doc.id,
                                "title": doc.title,
                                "type": doc.type,
                                "rel": lnk.rel,
                                "direction": "outbound",
                            }
                        )
                    except NotFoundError:
                        pass
            for lnk in in_links:
                if lnk.from_id not in seen:
                    seen.add(lnk.from_id)
                    try:
                        doc = ctx.store.get(lnk.from_id)
                        neighbors.append(
                            {
                                "id": doc.id,
                                "title": doc.title,
                                "type": doc.type,
                                "rel": lnk.rel,
                                "direction": "inbound",
                            }
                        )
                    except NotFoundError:
                        pass

            return {
                "doc_id": inp.doc_id,
                "neighbors": neighbors[: inp.max_neighbors],
                "count": min(len(neighbors), inp.max_neighbors),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_expand")
