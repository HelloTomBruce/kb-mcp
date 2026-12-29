"""MCP prompts (new-doc, link-analysis, ...) registered on the server instance."""

from typing import Any

from kb_mcp_lite.mcp_server.context import ToolContext
from kb_mcp_lite.mcp_server.templates import _DEFAULT_DOC_TEMPLATE, _DOC_TEMPLATES


def register_prompts(mcp: Any, ctx: ToolContext) -> None:
    """Register the prompt templates on ``mcp``."""

    # ---- Prompts ---------------------------------------------------------

    @mcp.prompt(
        name="new-doc",
        title="New Document",
        description="Create a new document with a type-specific Markdown template.",
    )
    def kb_prompt_new_doc(type: str = "decision") -> str:
        """Return a Markdown skeleton for a given document type.

        Args:
            type: Built-in type — project, decision, lesson, glossary, person,
                faq, api, runbook, release.

        Returns:
            A fill-in-the-blank Markdown template.
        """
        skeleton = _DOC_TEMPLATES.get(type, _DEFAULT_DOC_TEMPLATE)
        return (
            f"You are adding a **{type}** document to the knowledge base.\n\n"
            "Fill in this template:\n\n"
            f"{skeleton}\n\n"
            "After filling, call kb_add with type, title, body, and optional tags."
        )

    @mcp.prompt(
        name="link-analysis",
        title="Link Analysis",
        description="Analyse a document's link graph and suggest missing connections.",
    )
    def kb_prompt_link_analysis(id: str) -> str:
        """Analyse the link graph around a document and suggest missing links.

        Args:
            id: Document id to analyse (e.g. "proj/kb-mcp").

        Returns:
            A multi-step analysis workflow the agent can execute.
        """
        return (
            f"Analyse the link graph for document **{id}**.\n\n"
            "1. **Read the document** — call kb_get to fetch the full body.\n"
            "2. **Check backlinks** — use the kb://links/ resource to see "
            "which documents link to this one.\n"
            "3. **Check outlinks** — same resource; does this document "
            "reference other documents by id?\n"
            "4. **Search for related docs** — use kb_search with key terms "
            "from the body to find documents that should be linked but aren't.\n"
            "5. **Suggest new links** — call kb_link(from_id, to_id, "
            "rel='relates-to') for each missing connection.\n\n"
            "Consider especially:\n"
            "- Decisions that mention this context but aren't linked to it\n"
            "- Lessons learned that reference the same component\n"
            "- FAQ entries whose answer involves this document\n"
            "- Person documents listing this under their projects\n\n"
            "When done, summarise how many links were added."
        )

    # ---- Prompt: search-guide ----------------------------------------------

    @mcp.prompt(
        name="search-guide",
        title="Search Guide",
        description="Guide on how to search the knowledge base effectively.",
    )
    def kb_prompt_search_guide() -> str:
        """Return a guide on effective search strategies."""
        return (
            "## Knowledge Base Search Guide\n\n"
            "The knowledge base supports multiple search modes:\n\n"
            "### Search Modes\n"
            "- **`lexical`**: Exact token BM25 (AND-of-tokens). Best for precise queries.\n"
            "- **`fuzzy`**: Trigram BM25 — tolerates typos and partial words.\n"
            "- **`hybrid`** (default): Reciprocal-rank fusion of lexical + fuzzy + semantic.\n"
            "- **`rrf`**: Same as hybrid, with configurable RRF constant.\n"
            "- **`semantic`**: Vector similarity (requires an embedder).\n\n"
            "### Tips\n"
            '- Use **`kb_search`** tool with `mode="hybrid"` for best results.\n'
            '- Filter by `type` (e.g. `"decision"`, `"project"`) to narrow down.\n'
            "- Filter by `tags` to focus on a specific domain.\n"
            "- For browsing, use **`kb_list`** tool or the `kb://list/` resource.\n"
            "- For reading a single document, use the `kb://doc/{id}` resource.\n"
            "- To walk the link graph, use `kb://graph/{id}/{depth}`.\n"
            "- To understand available document types, read `kb://types`.\n\n"
            "### When to use what\n"
            "- **I know the exact id** → `kb://doc/...` resource or `kb_get` tool\n"
            '- **I know keywords** → `kb_search` with `mode="hybrid"`\n'
            "- **I want to explore** → `kb_list` or `kb://list/` resource\n"
            "- **I want related docs** → `kb://graph/...` resource\n"
        )

    # ---- Prompt: import-docs -----------------------------------------------

    @mcp.prompt(
        name="import-docs",
        title="Import Documents",
        description="Import documents from Markdown files into the knowledge base.",
    )
    def kb_prompt_import_docs() -> str:
        """Return a guide for importing documents."""
        return (
            "## Importing Documents\n\n"
            "You can import Markdown documents with YAML frontmatter into the knowledge base.\n\n"
            "### File Format\n"
            "Each `.md` file should have YAML frontmatter:\n\n"
            "```markdown\n"
            "---\n"
            "type: decision\n"
            "title: Use SQLite for storage\n"
            "tags: [database, sqlite]\n"
            "---\n"
            "Body content here...\n"
            "```\n\n"
            "### Using the CLI\n"
            "Batch import is a CLI-only lifecycle operation and is NOT available through "
            "this MCP server. Run `kb import <directory>` to batch-import all `.md` files, "
            "or `kb import <directory> --dry-run` to preview without writing.\n\n"
            "### Using kb_add\n"
            "For a single document, use the `kb_add` tool:\n"
            "```\n"
            'kb_add(type="decision", title="...", body="...", tags=["..."])\n'
            "```\n\n"
            "### Idempotent Re-import\n"
            "If a file has a `source` field matching an existing document's source, "
            "the import updates rather than duplicates.\n\n"
            "### What to import\n"
            "- Architecture Decision Records (ADRs)\n"
            "- Post-mortems and lessons learned\n"
            "- Project READMEs and onboarding docs\n"
            "- Glossary terms and definitions\n"
            "- FAQ entries\n"
        )

    # ---- Prompt: doctor ----------------------------------------------------

    @mcp.prompt(
        name="doctor",
        title="Health Check",
        description="Run a health check on the knowledge base to detect issues.",
    )
    def kb_prompt_doctor() -> str:
        """Return a guide for running knowledge base health checks."""
        return (
            "## Knowledge Base Health Check\n\n"
            "Run a health check to detect issues like:\n\n"
            "### Checks performed\n"
            "1. **Integrity check** — SQLite PRAGMA integrity_check\n"
            "2. **FTS sync** — FTS5 row count matches active documents\n"
            "3. **Orphan links** — No links pointing to non-existent documents\n"
            "4. **Valid type/title** — All documents have non-empty type and title\n\n"
            "### How to run\n"
            "1. Call the `kb_doctor` tool to run the health checks.\n"
            "2. Read `kb://types` to verify document types are registered.\n"
            "3. Read `kb://stats` to see document counts and trends.\n"
            "4. Read `kb://changes` to review recent modifications.\n\n"
            "### Common issues and fixes\n"
            "- **Orphan links**: A document was deleted but links pointing to it remain.\n"
            "  Use `kb_unlink` to clean them up.\n"
            "- **FTS mismatch**: Rebuild via the CLI (`kb reindex`); this operation is "
            "not available through MCP.\n"
            "- **Soft-deleted clutter**: Prune via the CLI (`kb prune`); this operation "
            "is not available through MCP.\n"
        )

    # ---- Prompt: maintenance -----------------------------------------------

    @mcp.prompt(
        name="maintenance",
        title="Maintenance",
        description="Guide for maintaining the knowledge base: prune, reindex, duplicate detection.",
    )
    def kb_prompt_maintenance() -> str:
        """Return a guide for knowledge base maintenance operations."""
        return (
            "## Knowledge Base Maintenance\n\n"
            "### Start with health\n"
            "Call `kb_doctor` first. If it reports orphan links or FTS drift, fix the "
            "MCP-reachable issues here and use the CLI for lifecycle operations.\n\n"
            "### Find duplicates\n"
            "Call `kb_duplicates` to scan for near-duplicate pairs. For a specific "
            "document, call `kb_similar` to see which documents are most related.\n\n"
            "### Merge duplicate documents\n"
            "1. Call `kb_get` on both documents to compare content.\n"
            "2. Merge content into the canonical document via `kb_update`.\n"
            "3. Re-link edges with `kb_link` to point references at the canonical id.\n"
            "4. Soft-delete the duplicate with `kb_delete`.\n\n"
            "### CLI-only lifecycle operations\n"
            "- `kb prune` hard-deletes old soft-deleted documents.\n"
            "- `kb reindex` rebuilds the FTS index.\n"
            "- `kb import` / `kb export` move Markdown files to and from the database.\n"
            "- `kb vault` manages vaults and Git sync.\n"
            "These operations are not exposed through this MCP server; do not claim to "
            "run them here.\n\n"
            "### Backup\n"
            "Use `kb export <directory>` from the CLI to create a Markdown backup "
            "suitable for version control integration.\n"
        )

    # ---- Prompt: onboarding ------------------------------------------------

    @mcp.prompt(
        name="onboarding",
        title="Knowledge Base Onboarding",
        description="Get an overview of what this knowledge base contains and how to use it.",
    )
    def kb_prompt_onboarding() -> str:
        """Return an onboarding overview for a new AI session."""
        return (
            "## Knowledge Base Onboarding\n\n"
            "This MCP server manages a **structured knowledge base** — "
            "a collection of Markdown documents with typed relationships.\n\n"
            "### Document Types\n"
            "- **project** — A project, repo, or initiative\n"
            "- **decision** — Architecture Decision Record (ADR)\n"
            "- **lesson** — Post-mortem / lessons learned\n"
            "- **glossary** — Term definition\n"
            "- **person** — A person the agent should recognise\n"
            "- **faq** — Frequently asked question\n"
            "- **api** — API endpoint documentation\n"
            "- **runbook** — Operational procedure or SOP\n"
            "- **release** — Release log and rollback notes\n\n"
            "### Quick Start\n"
            "1. Read `kb://stats` for an overview of what's stored.\n"
            "2. Read `kb://types` to see the full field schemas.\n"
            "3. List documents: `kb://list/` or `kb://list/{type}`.\n"
            "4. Search: `kb://search/{query}` resource or `kb_search` tool.\n"
            "5. Read a document: `kb://doc/{id}` resource or `kb_get` tool.\n"
            "6. Explore relationships: `kb://graph/{id}/{depth}`.\n"
            "7. Check recent changes: `kb://changes` resource.\n\n"
            "### Key Capabilities\n"
            "- **Full-text search** with lexical, fuzzy, semantic, and hybrid modes\n"
            "- **Linked graph** of typed relationships between documents\n"
            "- **Version history** — every change is tracked and revertible\n"
            "- **Similarity** — find related documents by semantic similarity\n"
            "- **Multi-vault** — isolate knowledge bases for different contexts\n"
            "- **Health & duplicates** — `kb_doctor` and `kb_duplicates` help audit "
            "the knowledge base\n\n"
            "### Need help?\n"
            "- Run the `search-guide` prompt for search tips.\n"
            "- Run the `doctor` prompt to check knowledge base health.\n"
            "- Run `kb://help/quickstart` for the quickstart guide.\n"
            "- Run `kb://help/architecture` for the architecture docs.\n"
        )
