# sqlite-kb-mcp

> **Learning / practice project.** I built this to understand the Model Context Protocol end to end: the protocol, the three primitives, packaging, and publishing. It works and is tested, but it is not production-hardened (no auth, single user, stdio only).

An [MCP](https://modelcontextprotocol.io) server that gives an AI assistant a searchable, persistent knowledge base. Documents live in SQLite and are searched with FTS5 full-text search, ranked by relevance.

Published on PyPI: [`sqlite-kb-mcp`](https://pypi.org/project/sqlite-kb-mcp/)

## Architecture

![Architecture](docs/architecture.svg)

- `server.py` is the MCP layer. Each tool, resource and prompt is a thin wrapper that validates input and calls `db.py`.
- `db.py` is the data layer. It has no MCP code, so it is tested on its own.
- SQLite holds a `documents` table plus an FTS5 index kept in sync by triggers.

## What it exposes

| Primitive | Items |
|-----------|-------|
| Tools | `add_document`, `search_documents`, `get_document`, `list_documents`, `update_document`, `delete_document` |
| Resources | `kb://documents`, `kb://documents/{doc_id}` |
| Prompts | `summarize_search`, `find_related` |

## Install

Requires [`uv`](https://docs.astral.sh/uv/). Add this to your MCP host config (Kiro: `.kiro/settings/mcp.json`, Claude Desktop: `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "knowledge-base": {
      "command": "uvx",
      "args": ["sqlite-kb-mcp"]
    }
  }
}
```

The database is stored in your user data directory. Set `KB_DB_PATH` to change it.

## Develop

```bash
uv sync
uv run pytest
uv run mcp dev src/mcp_knowledge_base/server.py   # MCP Inspector
```

## Decisions I made

| Topic | Chose | Over | Reason |
|-------|-------|------|--------|
| Transport | stdio | Streamable HTTP | The host runs the server locally, so nothing needs hosting. |
| Server type | Self-contained | Wrapper around an API | Owning the data layer shows more than re-wrapping an API. |
| SDK | `mcp` 1.x (`FastMCP`) | `mcp` 2.x (`MCPServer`) | More docs and examples for learning. |
| Database | SQLite + FTS5 | `LIKE` search, Postgres | Ranked search with no separate service to run. |
| Connections | One per call | One shared connection | Avoids SQLite threading issues. |
| Distribution | PyPI | Clone the repo | Users install a package, not source. |

## Known limits

- FTS5 matches whole words: `index` does not match `indexes`, but `index*` does.
- No authentication and no remote transport.
- Sampling, elicitation and roots (client-side MCP features) are not used.

## License

MIT
