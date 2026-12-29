"""Write-domain MCP tools (kb_add, kb_update, kb_delete, kb_restore,
kb_link, kb_unlink)."""

from typing import Any

from pydantic import ValidationError as PydanticValidationError

from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.models import (
    KbAddInput,
    KbDeleteInput,
    KbLinkInput,
    KbRestoreInput,
    KbUnlinkInput,
    KbUpdateInput,
)
from kb_mcp_lite.schema import (
    Document,
    DuplicateError,
    IntegrityError,
    NotFoundError,
    ValidationError,
    make_id,
)


def register_write(mcp: Any, ctx: ToolContext) -> None:
    """Register the write-domain tools on ``mcp``."""

    # ---- kb_add -----------------------------------------------------------

    @mcp.tool()
    def kb_add(
        type: str,  # matches MCP schema in architecture.md § 4.4
        title: str,
        body: str = "",
        tags: list[str] | None = None,
        aliases: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        source: str | None = None,
    ) -> Any:
        """Create a new document.

        BEST PRACTICE FOR AI AGENTS:
        After creating a document, if there are relevant related documents (e.g. a related project, decision, or topic), call the 'kb_link' tool to link them together to maintain graph connectivity.

        Args:
            type: Document type (e.g. "project", "decision").
            title: Document title (non-empty).
            body: Markdown body (default "").
            tags: List of tag strings (optional).
            aliases: Alternative IDs for this document (optional).
            metadata: Structured type-specific attributes dict (optional).
            source: Origin file path (optional, enables idempotent re-import).

        Returns:
            {id: new_document_id, status: "created", hint: "Remember to link this document using kb_link."}.
        """
        try:
            inp = KbAddInput(
                type=type,
                title=title,
                body=body,
                tags=tags,
                aliases=aliases,
                metadata=metadata,
                source=source,
            )
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_add")

        ctx.logger.info(
            "kb_add type=%r title=%r tags=%r aliases=%r metadata=%r source=%r",
            inp.type,
            inp.title,
            inp.tags,
            inp.aliases,
            inp.metadata,
            inp.source,
        )
        try:
            doc_id = make_id(inp.type, inp.title)
            doc = Document(
                id=doc_id,
                type=inp.type,
                title=inp.title,
                body=inp.body,
                tags=inp.tags or [],
                aliases=inp.aliases or [],
                metadata=inp.metadata or {},
                source=inp.source,
            )
            stored_id = ctx.store.add(doc)
            return {
                "id": stored_id,
                "status": "created",
                "agent_instruction": f"Please immediately call 'kb_link' to associate this new document '{stored_id}' with the project it belongs to (e.g. 'proj/xxx') or other related documents.",
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_add")

    # ---- kb_link ----------------------------------------------------------

    @mcp.tool()
    def kb_link(
        from_id: str,
        to_id: str,
        rel: str = "relates-to",
    ) -> Any:
        """Create a typed edge between two documents.

        Args:
            from_id: Source document id.
            to_id: Target document id.
            rel: Relation type (default "relates-to").

        Returns:
            {ok: True, from_id, to_id, rel}.
        """
        try:
            inp = KbLinkInput(from_id=from_id, to_id=to_id, rel=rel)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_link")

        ctx.logger.info("kb_link from=%r to=%r rel=%r", inp.from_id, inp.to_id, inp.rel)
        try:
            link = ctx.store.link(inp.from_id, inp.to_id, rel=inp.rel)
            return {
                "ok": True,
                "from_id": link.from_id,
                "to_id": link.to_id,
                "rel": link.rel,
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_link")

    # ---- kb_update --------------------------------------------------------

    @mcp.tool()
    def kb_update(
        id: str,
        title: str | None = None,
        body: str | None = None,
        tags: list[str] | None = None,
        aliases: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        source: str | None = None,
    ) -> Any:
        """Patch fields on an existing document.

        Only ``title``, ``body``, ``tags``, ``aliases``, ``metadata``, ``source`` may be
        changed. ``id``, ``type``, ``created_at`` are immutable.

        Args:
            id: Document id to update.
            title: New title (optional).
            body: New Markdown body (optional).
            tags: New tag list (optional; empty list clears tags).
            aliases: New alias list (optional; empty list clears aliases).
            metadata: Structured type-specific attributes dict (optional; replaces
                the whole metadata dict — pass {} to clear).
            source: New source path (optional).

        Returns:
            {ok: True, id, updated_at}.
        """
        try:
            inp = KbUpdateInput(
                id=id,
                title=title,
                body=body,
                tags=tags,
                aliases=aliases,
                metadata=metadata,
                source=source,
            )
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_update")

        fields: dict[str, object] = {}
        if inp.title is not None:
            fields["title"] = inp.title
        if inp.body is not None:
            fields["body"] = inp.body
        if inp.tags is not None:
            fields["tags"] = inp.tags
        if inp.aliases is not None:
            fields["aliases"] = inp.aliases
        if inp.metadata is not None:
            fields["metadata"] = inp.metadata
        if inp.source is not None:
            fields["source"] = inp.source

        if not fields:
            return ctx.raise_tool_error(
                ValidationError("update requires at least one field"), "kb_update"
            )

        ctx.logger.info("kb_update id=%r fields=%s", inp.id, sorted(fields.keys()))
        try:
            doc = ctx.store.update(inp.id, **fields)
            return {"ok": True, "id": doc.id, "updated_at": doc.updated_at.isoformat()}
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_update")

    # ---- kb_delete --------------------------------------------------------

    @mcp.tool()
    def kb_delete(id: str) -> Any:
        """Soft-delete a document by id.

        Idempotent: deleting an already-deleted document is a no-op.
        Use ``kb doctor`` and ``kb prune`` (CLI) for hard deletion.

        Args:
            id: Document id to delete.

        Returns:
            {ok: True, id}.
        """
        try:
            inp = KbDeleteInput(id=id)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_delete")

        ctx.logger.info("kb_delete id=%r", inp.id)
        try:
            ctx.store.delete(inp.id)
            return {"ok": True, "id": inp.id}
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_delete")

    # ---- kb_unlink --------------------------------------------------------

    @mcp.tool()
    def kb_unlink(
        from_id: str,
        to_id: str,
        rel: str | None = None,
    ) -> Any:
        """Remove typed edges between two documents.

        If ``rel`` is None, all edges between ``from_id`` and ``to_id`` are
        removed. Returns the count of edges removed.

        Args:
            from_id: Source document id.
            to_id: Target document id.
            rel: Relation type (default: remove all relations).

        Returns:
            {ok: True, removed: N, from_id, to_id, rel}.
        """
        try:
            inp = KbUnlinkInput(from_id=from_id, to_id=to_id, rel=rel)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_unlink")

        ctx.logger.info("kb_unlink from=%r to=%r rel=%r", inp.from_id, inp.to_id, inp.rel)
        try:
            n = ctx.store.unlink(inp.from_id, inp.to_id, rel=inp.rel)
            return {
                "ok": True,
                "removed": n,
                "from_id": inp.from_id,
                "to_id": inp.to_id,
                "rel": inp.rel,
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_unlink")

    @mcp.tool()
    def kb_restore(id: str, version: int | None = None) -> Any:
        """Restore a document to a previous version.

        Args:
            id: Document id.
            version: Version id to restore to (default: most recent).

        Returns:
            {ok: True, id, version, restored_at}.
        """
        try:
            inp = KbRestoreInput(id=id, version=version)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_restore")

        ctx.logger.info("kb_restore id=%r version=%r", inp.id, inp.version)
        try:
            doc = ctx.store.restore(inp.id, version_id=inp.version)
            return {
                "ok": True,
                "id": doc.id,
                "version": inp.version,
                "restored_at": doc.updated_at.isoformat(),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_restore")

    # ---- kb_restore_deleted -----------------------------------------------

    @mcp.tool()
    def kb_restore_deleted(id: str) -> Any:
        """Restore a soft-deleted document.

        Args:
            id: Document id.

        Returns:
            {ok: True, id, restored_at}.
        """
        try:
            inp = KbRestoreInput(id=id)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_restore_deleted")

        ctx.logger.info("kb_restore_deleted id=%r", inp.id)
        try:
            doc = ctx.store.restore_deleted(inp.id)
            return {
                "ok": True,
                "id": doc.id,
                "restored_at": doc.updated_at.isoformat(),
            }
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_restore_deleted")
