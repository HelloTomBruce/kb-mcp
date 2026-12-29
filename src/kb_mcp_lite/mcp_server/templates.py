"""Document templates and help docs served over MCP."""


# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

_DOC_TEMPLATES: dict[str, str] = {
    "project": (
        "# {title}\n\n"
        "## Purpose\n\n"
        "(What does this project do? Why does it exist?)\n\n"
        "## Stack\n\n"
        "- Language:\n- Framework:\n- Database:\n- Infrastructure:\n\n"
        "## Status\n\n"
        "(active / maintenance / archived)\n\n"
        "## Owners\n\n"
        "(who maintains this)\n\n"
        "## Links\n\n"
        "- Related docs: \n"
    ),
    "decision": (
        "# {title}\n\n"
        "## Context\n\n"
        "(What prompted this decision? What problem does it solve?)\n\n"
        "## Options Considered\n\n"
        "- Option A: \n- Option B: \n\n"
        "## Decision\n\n"
        "(Chosen option and why)\n\n"
        "## Consequences\n\n"
        "(What does this decision affect? Any follow-up work?)\n\n"
    ),
    "lesson": (
        "# {title}\n\n"
        "## What Happened\n\n"
        "(Description of the situation)\n\n"
        "## Root Cause\n\n"
        "(Why did it happen?)\n\n"
        "## Resolution\n\n"
        "(How was it fixed or mitigated?)\n\n"
        "## Prevention\n\n"
        "(How to avoid this in the future)\n\n"
    ),
    "glossary": (
        "# {title}\n\n"
        "## Definition\n\n"
        "(One-sentence definition of the term)\n\n"
        "## Details\n\n"
        "(Elaboration, examples, or context)\n\n"
        "## Related Terms\n\n"
        "- \n\n"
    ),
    "person": (
        "# {title}\n\n"
        "## Role\n\n"
        "(Title / responsibility)\n\n"
        "## Expertise\n\n"
        "- \n\n"
        "## Projects\n\n"
        "- \n\n"
    ),
    "faq": (
        "# {title}\n\n## Answer\n\n(Concise answer to the question)\n\n## References\n\n- \n\n"
    ),
    "api": (
        "# {title}\n\n"
        "## Endpoint\n\n"
        "(Path and HTTP method)\n\n"
        "## Request\n\n"
        "(Parameters, headers, and request body)\n\n"
        "## Response\n\n"
        "(Success and error response shapes)\n\n"
        "## Auth & Errors\n\n"
        "(Authentication, rate limits, and error codes)\n\n"
    ),
    "runbook": (
        "# {title}\n\n"
        "## Trigger\n\n"
        "(When to run this procedure)\n\n"
        "## Prerequisites\n\n"
        "- \n\n"
        "## Steps\n\n"
        "1. \n2. \n3. \n\n"
        "## Verification\n\n"
        "(How to confirm success)\n\n"
        "## Rollback\n\n"
        "(What to do if something fails)\n\n"
    ),
    "release": (
        "# {title}\n\n"
        "## Version & Date\n\n"
        "(Version number and release date)\n\n"
        "## Changes\n\n"
        "- \n\n"
        "## Impact\n\n"
        "(Breaking changes, migrations, affected users)\n\n"
        "## Rollback\n\n"
        "(How to revert if needed)\n\n"
    ),
}

_DEFAULT_DOC_TEMPLATE = _DOC_TEMPLATES["decision"]
_HELP_DOCS = ("architecture", "cli-reference", "quickstart")
