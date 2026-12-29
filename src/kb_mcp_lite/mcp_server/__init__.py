"""FastMCP server for kb-mcp.

Exposes tools, Resources, and Prompts over stdio transport:

**Tools (17):** kb_search, kb_get, kb_add, kb_link, kb_list, kb_update,
kb_delete, kb_unlink, kb_history, kb_restore, kb_diff, kb_restore_deleted,
kb_doctor, kb_similar, kb_duplicates, kb_diff_check, kb_query_relations

**Resources (13):** kb://doc/{id}, kb://links/{id},
kb://types, kb://stats, kb://graph/{id}[/{depth}],
kb://list[/{type}], kb://changes, kb://history/{id},
kb://search/{query}, kb://export/{id}, kb://help/{doc}

**Prompts (7):** new-doc(type), link-analysis(id), search-guide, import-docs,
doctor, maintenance, onboarding

Error codes:

| kb-mcp exception   | MCP code | Meaning          |
|--------------------|----------|------------------|
| ValidationError    | -32602   | Invalid params   |
| NotFoundError      | -32004   |                  |
| DuplicateError     | -32005   |                  |
| IntegrityError     | -32603   | Internal error   |
| Other              | -32603   | Internal error   |

Logging: structured JSON to stderr only; body content is never logged
(privacy NFR-O-2).
"""

from kb_mcp_lite.mcp_server.app import _create_store as _create_store
from kb_mcp_lite.mcp_server.app import _make_server as _make_server
from kb_mcp_lite.mcp_server.app import run as run

from kb_mcp_lite.mcp_server.errors import _JsonFormatter as _JsonFormatter
from kb_mcp_lite.mcp_server.errors import _mcp_error as _mcp_error
from kb_mcp_lite.mcp_server.errors import _setup_logging as _setup_logging

from kb_mcp_lite.mcp_server.instructions import _SERVER_INSTRUCTIONS as _SERVER_INSTRUCTIONS

from kb_mcp_lite.mcp_server.models import KbSearchInput as KbSearchInput
from kb_mcp_lite.mcp_server.models import KbGetInput as KbGetInput
from kb_mcp_lite.mcp_server.models import KbAddInput as KbAddInput
from kb_mcp_lite.mcp_server.models import KbLinkInput as KbLinkInput
from kb_mcp_lite.mcp_server.models import KbListInput as KbListInput
from kb_mcp_lite.mcp_server.models import KbUpdateInput as KbUpdateInput
from kb_mcp_lite.mcp_server.models import KbDeleteInput as KbDeleteInput
from kb_mcp_lite.mcp_server.models import KbUnlinkInput as KbUnlinkInput
from kb_mcp_lite.mcp_server.models import KbSimilarInput as KbSimilarInput
from kb_mcp_lite.mcp_server.models import KbDuplicatesInput as KbDuplicatesInput
from kb_mcp_lite.mcp_server.models import KbDiffCheckInput as KbDiffCheckInput
from kb_mcp_lite.mcp_server.models import KbGraphQueryInput as KbGraphQueryInput
from kb_mcp_lite.mcp_server.models import KbImpactInput as KbImpactInput
from kb_mcp_lite.mcp_server.models import KbDecisionChainInput as KbDecisionChainInput
from kb_mcp_lite.mcp_server.models import KbRelSpecInput as KbRelSpecInput
from kb_mcp_lite.mcp_server.models import KbExpandInput as KbExpandInput

from kb_mcp_lite.mcp_server.templates import (
    _DEFAULT_DOC_TEMPLATE as _DEFAULT_DOC_TEMPLATE,
    _DOC_TEMPLATES as _DOC_TEMPLATES,
    _HELP_DOCS as _HELP_DOCS,
)


__all__ = [
    "KbAddInput",
    "KbDeleteInput",
    "KbDuplicatesInput",
    "KbGetInput",
    "KbLinkInput",
    "KbListInput",
    "KbSearchInput",
    "KbSimilarInput",
    "KbUnlinkInput",
    "KbUpdateInput",
    "run",
]


# Allow ``python -m kb_mcp_lite.mcp_server`` to start the server directly
# (avoids Click's stdin/stdout interaction).
if __name__ == "__main__":
    run()
