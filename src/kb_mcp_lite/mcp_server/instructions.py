"""System instructions for the MCP server."""

# Sent in the initialize handshake response; clients inject it into the
# model context, so it must stay short and pointer-style.
_SERVER_INSTRUCTIONS = (
    "A structured knowledge base: Markdown documents of typed models "
    "(decision, project, lesson, glossary, person, faq, api, runbook, "
    "release) with version history, typed graph edges, and hybrid "
    "BM25+vector search.\n"
    "Typical flow: kb_search to find, kb_get to read, kb_add / kb_update "
    "to write, kb_link to connect, kb_query_relations / kb_impact to "
    "traverse the graph, kb_doctor to check health. Edge types must come "
    "from the kb_rel_spec vocabulary.\n"
    "For a full tour run the 'onboarding' prompt or read "
    "kb://help/quickstart. Tool errors return isError=true with JSON text "
    '{"error": {"code": <int>, "message": <str>}}.'
)
