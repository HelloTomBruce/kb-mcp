"""MCP resources (kb://...) registered on the FastMCP/MCPServer instance."""

import json
from typing import Any

from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.templates import _HELP_DOCS
from kb_mcp_lite.md_io import render_document
from kb_mcp_lite.schema import IntegrityError, NotFoundError, ValidationError


def register_resources(mcp: Any, ctx: ToolContext) -> None:
    """Register the ``kb://`` resources on ``mcp``."""

    # ---- Resources -------------------------------------------------------

    @mcp.resource(
        "kb://doc/{id}",
        name="doc",
        description="Full document by id (JSON)",
        mime_type="application/json",
    )
    def kb_resource_doc(id: str) -> str:
        """Return the full document as JSON.

        Args:
            id: Document ID.

        Returns:
            JSON string of the full document.
        """
        ctx.logger.info("resource kb://doc/%s", id)
        try:
            doc = ctx.store.get(id)
            return json.dumps(doc.model_dump(mode="json"), ensure_ascii=False)
        except NotFoundError:
            return json.dumps({"error": "not_found", "id": id})
        except (ValidationError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    @mcp.resource(
        "kb://links/{id}",
        name="links",
        description="Backlinks and outlinks for a document (JSON)",
        mime_type="application/json",
    )
    def kb_resource_links(id: str) -> str:
        """Return the links (inbound + outbound) for a document.

        Args:
            id: Document ID.

        Returns:
            JSON object with backlinks and outlinks arrays.
        """
        ctx.logger.info("resource kb://links/%s", id)
        try:
            backlinks = ctx.store.backlinks(id)
            outlinks = ctx.store.outlinks(id)
            return json.dumps(
                {
                    "doc_id": id,
                    "backlinks": [{"from_id": lnk.from_id, "rel": lnk.rel} for lnk in backlinks],
                    "outlinks": [{"to_id": lnk.to_id, "rel": lnk.rel} for lnk in outlinks],
                },
                ensure_ascii=False,
            )
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    @mcp.resource(
        "kb://types",
        name="types",
        description="Registered document types with their JSON field schemas",
        mime_type="application/json",
    )
    def kb_resource_types() -> str:
        """Return the list of registered document types and their pydantic field
        schemas.

        Returns:
            JSON object: ``{types: [{name, description, fields: [...]}], count: N}``.
        """
        ctx.logger.info("resource kb://types")
        try:
            from kb_mcp_lite.schema import default_registry

            types_info = []
            for name in default_registry.known_types():
                model = default_registry.model_for(name)
                fields = []
                for fname, finfo in model.model_fields.items():
                    fields.append(
                        {
                            "name": fname,
                            "type": str(finfo.annotation),
                            "required": finfo.is_required(),
                            "default": repr(finfo.default) if finfo.default is not None else None,
                        }
                    )
                types_info.append(
                    {
                        "name": name,
                        "description": (model.__doc__ or "").strip(),
                        "fields": fields,
                    }
                )
            return json.dumps(
                {"types": types_info, "count": len(types_info)},
                ensure_ascii=False,
            )
        except (ValidationError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    @mcp.resource(
        "kb://stats",
        name="stats",
        description="Knowledge base statistics (document counts, links, recent changes)",
        mime_type="application/json",
    )
    def kb_resource_stats() -> str:
        """Return knowledge base statistics.

        Returns:
            JSON string of stats dict.
        """
        ctx.logger.info("resource kb://stats")
        try:
            stats = ctx.store.stats()
            return json.dumps(stats, ensure_ascii=False)
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    @mcp.resource(
        "kb://graph/{id}",
        name="graph",
        description="Subgraph centred on a document (depth 2); JSON with nodes and edges",
        mime_type="application/json",
    )
    def kb_resource_graph(id: str) -> str:
        """Return the subgraph (depth 2) centred on a document.

        Args:
            id: Document ID.

        Returns:
            JSON string with node ids and edges.
        """
        ctx.logger.info("resource kb://graph/%s", id)
        try:
            sub = ctx.store.subgraph(id, depth=2)
            return json.dumps(sub, ensure_ascii=False)
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    @mcp.resource(
        "kb://graph/{id}/{depth}",
        name="graph-depth",
        description="Subgraph centred on a document at a given depth; JSON with nodes and edges",
        mime_type="application/json",
    )
    def kb_resource_graph_depth(id: str, depth: str) -> str:
        """Return the subgraph at a custom depth centred on a document.

        Args:
            id: Document ID.
            depth: Traversal depth (1, 2, 3, …).

        Returns:
            JSON string with node ids and edges.
        """
        ctx.logger.info("resource kb://graph/%s depth=%s", id, depth)
        try:
            n = int(depth)
            if n < 1 or n > 8:
                return json.dumps({"error": f"depth must be 1..8 (got {depth})"})
            sub = ctx.store.subgraph(id, depth=n)
            return json.dumps(sub, ensure_ascii=False)
        except ValueError:
            return json.dumps({"error": f"invalid depth {depth!r}"})
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    # ---- Resource: kb://list ------------------------------------------------

    @mcp.resource(
        "kb://list",
        name="list",
        description="List all documents, sorted by updated_at DESC (JSON)",
        mime_type="application/json",
    )
    def kb_resource_list() -> str:
        """Return a summary list of all active documents."""
        ctx.logger.info("resource kb://list")
        try:
            docs = ctx.store.list(limit=1000)
            return json.dumps(
                {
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
                },
                ensure_ascii=False,
            )
        except (ValidationError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    @mcp.resource(
        "kb://list/{type}",
        name="list-type",
        description="List documents of a specific type (JSON)",
        mime_type="application/json",
    )
    def kb_resource_list_type(type: str) -> str:
        """Return a summary list of documents filtered by type."""
        ctx.logger.info("resource kb://list type=%r", type)
        try:
            docs = ctx.store.list(type=type, limit=1000)
            return json.dumps(
                {
                    "type": type,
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
                },
                ensure_ascii=False,
            )
        except (ValidationError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    # ---- Resource: kb://changes --------------------------------------------

    @mcp.resource(
        "kb://changes",
        name="changes",
        description="Recent changes to the knowledge base (audit log, JSON)",
        mime_type="application/json",
    )
    def kb_resource_changes() -> str:
        """Return the most recent audit log entries."""
        ctx.logger.info("resource kb://changes")
        try:
            log = ctx.store.audit_log(limit=50)
            return json.dumps(
                {"changes": log, "count": len(log)},
                ensure_ascii=False,
            )
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    # ---- Resource: kb://history --------------------------------------------

    @mcp.resource(
        "kb://history/{id}",
        name="history",
        description="Version history for a document (JSON)",
        mime_type="application/json",
    )
    def kb_resource_history(id: str) -> str:
        """Return the version history for a document."""
        ctx.logger.info("resource kb://history id=%r", id)
        try:
            history = ctx.store.document_history(id)
            return json.dumps(
                {"id": id, "history": history, "count": len(history)},
                ensure_ascii=False,
            )
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    # ---- Resource: kb://search ---------------------------------------------

    @mcp.resource(
        "kb://search/{query}",
        name="search",
        description="Search results for a query (JSON, hybrid mode)",
        mime_type="application/json",
    )
    def kb_resource_search(query: str) -> str:
        """Return search results for a query using hybrid mode."""
        ctx.logger.info("resource kb://search query=%r", query)
        try:
            hits = ctx.store.search(query, limit=20, mode="hybrid")
            return json.dumps(
                {
                    "query": query,
                    "hits": [
                        {
                            "id": h.doc.id,
                            "title": h.doc.title,
                            "type": h.doc.type,
                            "snippet": h.snippet,
                            "score": h.score,
                        }
                        for h in hits
                    ],
                    "count": len(hits),
                },
                ensure_ascii=False,
            )
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return json.dumps({"error": str(e)})

    # ---- Resource: kb://export ---------------------------------------------

    @mcp.resource(
        "kb://export/{id}",
        name="export",
        description="Full document body as Markdown",
        mime_type="text/markdown",
    )
    def kb_resource_export(id: str) -> str:
        """Return the document rendered as round-trippable Markdown."""
        ctx.logger.info("resource kb://export id=%r", id)
        try:
            doc = ctx.store.get(id)
            return render_document(doc, outlinks=ctx.store.outlinks(id))
        except (ValidationError, NotFoundError, IntegrityError) as e:
            return f"# Error\n\nCould not export document {id!r}: {e}"

    # ---- Resource: kb://help -----------------------------------------------

    @mcp.resource(
        "kb://help/{doc}",
        name="help",
        description="Built-in documentation (e.g. quickstart, architecture) — Markdown",
        mime_type="text/markdown",
    )
    def kb_resource_help(doc: str) -> str:
        """Return a built-in help document packaged with the server."""
        ctx.logger.info("resource kb://help doc=%r", doc)
        try:
            from importlib import resources

            if doc not in _HELP_DOCS:
                available = ", ".join(_HELP_DOCS)
                return (
                    f"# Not Found\n\nHelp document `{doc}` not found."
                    f"\n\nAvailable documents: {available}"
                )
            help_dir = resources.files("kb_mcp_lite").joinpath("help")
            help_file = help_dir.joinpath(f"{doc}.md")
            return help_file.read_text(encoding="utf-8")
        except OSError as e:
            return f"# Error\n\nCould not read help document: {e}"
