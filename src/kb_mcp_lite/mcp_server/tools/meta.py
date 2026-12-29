"""Metadata/ops-domain MCP tools (kb_doctor, kb_embed_*, kb_diff_check,
kb_schedule_*)."""

from typing import Any

from pydantic import ValidationError as PydanticValidationError

from kb_mcp_lite.mcp_server.app import _create_store
from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.models import KbDiffCheckInput
from kb_mcp_lite.schema import DuplicateError, IntegrityError, NotFoundError, ValidationError
from kb_mcp_lite.vault import VaultError


def register_meta(mcp: Any, ctx: ToolContext) -> None:
    """Register the metadata/ops-domain tools on ``mcp``."""

    # ---- kb_doctor --------------------------------------------------------

    @mcp.tool()
    def kb_doctor() -> Any:
        """Run knowledge base health checks.

        Returns:
            A DoctorReport dict with ``ok`` and ``checks``.
        """
        ctx.logger.info("kb_doctor")
        try:
            report = ctx.store.doctor()
            return report.model_dump(mode="json")
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_doctor")

    # ---- kb_embed_status / kb_embed_retry ---------------------------------

    @mcp.tool()
    def kb_embed_status() -> Any:
        """Show the embedding queue status (counts + oldest pending/failed).

        Since v0.8 embeddings are produced asynchronously by a background
        worker draining an ``embedding_queue``; this tool reports how the
        queue looks right now.

        Returns:
            {embedder_enabled, dim, indexed_documents,
             queue: {pending, in_progress, done, failed},
             total_enqueued, oldest_pending, oldest_failed}.
        """
        ctx.logger.info("kb_embed_status")
        try:
            return ctx.store.embedding_status()
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_embed_status")

    @mcp.tool()
    def kb_embed_retry(doc_id: str | None = None) -> Any:
        """Re-queue embedding jobs that are not currently pending.

        Args:
            doc_id: Re-run this single document (also works from
                ``done`` / ``in_progress``). When omitted, every
                ``failed`` job is reset to pending.

        Returns:
            {ok: True, retried: int, doc_id: str | None}.

        NOTE: this only re-queues the row back to ``pending`` — it does
        not embed anything itself. The row is drained asynchronously by
        the store's background worker (``auto_start_worker=True``, the
        default here), so ``kb_embed_status`` may briefly show it as
        ``pending`` before the worker picks it up. If no worker is ever
        running (a store opened with ``auto_start_worker=False``, e.g. in
        tests), the row stays ``pending``; drain it synchronously from
        code via ``SqliteStore.process_embedding_queue``.
        """
        ctx.logger.info("kb_embed_retry doc_id=%r", doc_id)
        try:
            moved = ctx.store.retry_embedding(doc_id=doc_id)
            return {"ok": True, "retried": moved, "doc_id": doc_id}
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError) as e:
            return ctx.raise_tool_error(e, "kb_embed_retry")

    # ---- kb_diff_check ----------------------------------------------------

    @mcp.tool()
    def kb_diff_check(cwd: str | None = None, vault: str | None = None) -> Any:
        """Analyze git repository diff and proactively recommend mandatory ADRs, lessons, and constraints.

        Args:
            cwd: Working directory of the git repo (default: current directory).
            vault: Optional vault name to query constraints from.

        Returns:
            {has_recommendations, decisions, lessons, apis, prompt_context}.
        """
        from kb_mcp_lite.context_guard import ContextGuard

        try:
            inp = KbDiffCheckInput(cwd=cwd, vault=vault)
        except PydanticValidationError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_diff_check")

        ctx.logger.info("kb_diff_check cwd=%r vault=%r", inp.cwd, inp.vault)
        try:
            target_store = _create_store(inp.vault) if inp.vault else ctx.store
            try:
                guard = ContextGuard(store=target_store)
                return guard.evaluate_diff(cwd=inp.cwd)
            finally:
                if inp.vault:
                    target_store.close()
        except (ValidationError, NotFoundError, DuplicateError, IntegrityError, VaultError) as e:
            return ctx.raise_tool_error(e, "kb_diff_check")

    # ---- kb_schedule_list (v0.8 特性 #7) -----------------------------------

    @mcp.tool()
    def kb_schedule_list() -> Any:
        """List all registered scheduled tasks.

        Returns:
            List of task dicts: {name, description}.
        """
        ctx.logger.info("kb_schedule_list")
        try:
            from kb_mcp_lite.scheduler import TASK_REGISTRY

            return {
                "tasks": [
                    {"name": name, "description": cls.description}
                    for name, cls in TASK_REGISTRY.items()
                ],
                "count": len(TASK_REGISTRY),
            }
        except Exception as e:
            return ctx.raise_tool_error(e, "kb_schedule_list")

    # ---- kb_schedule_status (v0.8 特性 #7) ---------------------------------

    @mcp.tool()
    def kb_schedule_status() -> Any:
        """Show scheduler status and next run times.

        Returns:
            {running, jobs: [{id, next_run}], history_count}.
        """
        ctx.logger.info("kb_schedule_status")
        try:
            from kb_mcp_lite.config import load_config
            from kb_mcp_lite.scheduler import TaskScheduler

            config = load_config()
            scheduler = TaskScheduler(ctx.store, config)
            return scheduler.get_status()
        except Exception as e:
            return ctx.raise_tool_error(e, "kb_schedule_status")

    # ---- kb_schedule_run (v0.8 特性 #7) ------------------------------------

    @mcp.tool()
    def kb_schedule_run(
        task_name: str,
    ) -> Any:
        """Manually trigger a scheduled task.

        Args:
            task_name: Name of the task to run (e.g. 'auto-commit').

        Returns:
            {task_name, status, duration_ms, error?}.
        """
        ctx.logger.info("kb_schedule_run task_name=%r", task_name)
        try:
            from kb_mcp_lite.config import load_config
            from kb_mcp_lite.scheduler import TaskScheduler

            config = load_config()
            scheduler = TaskScheduler(ctx.store, config)
            run = scheduler.run_task_now(task_name)
            return {
                "task_name": run.task_name,
                "status": run.status,
                "duration_ms": run.duration_ms,
                "error": run.error,
            }
        except ValueError as e:
            return ctx.raise_tool_error(ValidationError(str(e)), "kb_schedule_run")
        except Exception as e:
            return ctx.raise_tool_error(e, "kb_schedule_run")

    # ---- kb_schedule_history (v0.8 特性 #7) ---------------------------------

    @mcp.tool()
    def kb_schedule_history(
        limit: int = 20,
    ) -> Any:
        """Show task execution history.

        Args:
            limit: Max records to return (default 20).

        Returns:
            List of history records: {task_name, started_at, finished_at, status, duration_ms, error, triggered_by}.
        """
        ctx.logger.info("kb_schedule_history limit=%d", limit)
        try:
            rows = ctx.store._conn.execute(
                """
                SELECT task_name, started_at, finished_at, status, duration_ms, error, triggered_by
                FROM schedule_history
                ORDER BY started_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return {
                "history": [dict(r) for r in rows],
                "count": len(rows),
            }
        except Exception as e:
            return ctx.raise_tool_error(e, "kb_schedule_history")
