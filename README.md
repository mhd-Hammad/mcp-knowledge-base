# sqlite-kb-mcp

A [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server that gives an
AI assistant a searchable, persistent knowledge base. Documents are stored in SQLite and
searched with FTS5 full-text search ranked by relevance.

**Published on PyPI:** [`sqlite-kb-mcp`](https://pypi.org/project/sqlite-kb-mcp/) ·
install and run with `uvx sqlite-kb-mcp`.

It is a **self-contained** MCP server: it owns its own data and logic rather than wrapping
an external API. The SQLite database *is* the application; MCP is the interface an AI host
(Kiro, Claude Desktop, any MCP client) talks to it through.

> This started as a learning project: a deliberate, stage-by-stage build to understand MCP
> end to end. The [Project journey & key decisions](#project-journey--key-decisions) section
> below documents what was chosen at each stage and why.

## Features

- **Tools** — add, search, get, list, update, and delete documents.
- **Resources** — read documents by URI (`kb://documents`, `kb://documents/{id}`).
- **Prompts** — reusable templates (`summarize_search`, `find_related`).
- **Full-text search** — SQLite FTS5 with BM25 relevance ranking, not naive `LIKE`.
- **Input validation** — Pydantic field constraints surfaced in the generated tool schemas.

## Installation

Add the server to your MCP host's config. No clone, no paths — `uvx` fetches it from PyPI:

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

- **Kiro** — put this in `.kiro/settings/mcp.json` (workspace) or `~/.kiro/settings/mcp.json` (user).
- **Claude Desktop** — put this in `claude_desktop_config.json`.

`uvx` downloads and runs the published package on demand, so users never touch the source.

> `autoApprove` is intentionally omitted here: auto-approving tool calls is a personal trust
> decision. Add it in your own config if you want read-only tools to run without a prompt.

## What it exposes

### Tools

| Tool | Description |
|------|-------------|
| `add_document(title, content, tags="")` | Add a document. |
| `search_documents(query, limit=10)` | Full-text search, ranked by relevance. |
| `get_document(doc_id)` | Fetch one document by id. |
| `list_documents()` | List all documents, newest first. |
| `update_document(doc_id, ...)` | Update provided fields. |
| `delete_document(doc_id)` | Delete a document. |

### Resources

| URI | Description |
|-----|-------------|
| `kb://documents` | All documents, as JSON. |
| `kb://documents/{doc_id}` | One document, as JSON. |

### Prompts

| Prompt | Description |
|--------|-------------|
| `summarize_search(query, limit=5)` | Searches the KB and asks the model to summarize (data embedded). |
| `find_related(topic)` | Instructs the model to find related documents using the search tool. |

## Architecture

```
MCP host  ──stdio──►  server.py  ──►  db.py  ──►  knowledge.db
(Kiro/Claude)         (MCP layer)     (logic)     (SQLite + FTS5)
```

- **`server.py`** — the MCP interface. Each tool/resource/prompt is a thin wrapper that
  validates input and delegates to `db.py`. No business logic lives here.
- **`db.py`** — pure data-access logic. Knows nothing about MCP, so it is independently
  testable. Opens a connection per call to avoid SQLite threading issues.
- **SQLite + FTS5** — a `documents` table plus a `documents_fts` external-content virtual
  table. Triggers keep the search index in sync automatically, so CRUD touches only the
  main table.

This separation of concerns means the whole data layer is tested without any MCP machinery.

## Project journey & key decisions

This project was built in deliberate stages, understanding each layer before moving on.
Each stage involved real decisions; the reasoning is recorded here.

### Decisions at a glance (what I chose, and what I chose against)

Part of the learning was understanding the *alternatives* at each fork — not just the path
taken. These are the deliberate trade-offs:

| Decision | Chosen | Considered but **not** used | Why |
|----------|--------|-----------------------------|-----|
| **Transport** | **stdio** (local subprocess) | Streamable HTTP (remote service) | The host launches the server locally, so no hosting/deployment is needed. HTTP would make it a remote, deployable service — understood, but out of scope for a local single-user tool. |
| **Server type** | **Self-contained** (owns its SQLite data) | Adapter wrapping an external API (e.g. GitHub) | Owning the data layer proves more than re-wrapping an API — and wrapping something reachable by plain tools adds little value. |
| **Language** | **Python** | TypeScript (the reference SDK) | Leveraged existing FastAPI knowledge; FastMCP mirrors it closely. |
| **SDK version** | **`mcp` 1.x (`FastMCP`)** | `mcp` 2.x (`MCPServer`) | 1.x matches most existing docs/examples — better for learning; 2.x is a sparse, breaking redesign. |
| **Database** | **SQLite** | Postgres / a server DB | File-based fits a local subprocess; no separate service to run. |
| **Search** | **FTS5 + BM25 ranking** | `LIKE '%term%'` substring scan | Real ranked search vs. a slow, unranked linear scan. |
| **DB connection** | **Per-call connection** | One shared global connection | Avoids SQLite threading/locking pitfalls. Managed lifespan is a possible later upgrade. |
| **Distribution** | **Published to PyPI** (`uvx sqlite-kb-mcp`) | Tell users to clone the repo | Users install a package, not source — the standard, frictionless path. |
| **DB location** | **Per-user data dir**, `KB_DB_PATH` override | Inside the package folder | `site-packages` may be read-only, and bundling would ship local data. |
| **Client-side features** | **None** (server primitives only) | Sampling / elicitation / roots | Understood, but client-side concerns relevant mainly to richer/remote setups — intentionally out of scope. |
| **Auth** | **None** | OAuth 2.1 | Only relevant to HTTP/remote deployments, which this isn't. |

### Stage 0 — Language & SDK

- **Python over TypeScript.** Both are first-class for MCP; chose Python for existing
  FastAPI familiarity (FastMCP mirrors FastAPI's decorator + type-hint style).
- **Pinned the SDK to `mcp` 1.x (`FastMCP`), not 2.x (`MCPServer`).** 2.x is a breaking
  redesign with sparse docs; 1.x matches the bulk of existing examples — better for
  learning with support. Migrating to 2.x later is a natural follow-up.

### Stage 1–2 — Minimal server, seen on the wire

- Built the smallest possible server (one `echo` tool) first, purely to watch the protocol
  run — `initialize` handshake, `tools/list`, `tools/call` — in the **MCP Inspector**.
- Confirmed the core value of the SDK: no handshake / JSON-RPC / schema code is written by
  hand. Tool schemas are generated from docstrings and type hints.

### Stage 3 — Data layer (SQLite + FTS5)

- **SQLite, not a server database.** An MCP server is a local subprocess; a file-based DB
  needs no separate service and makes the project portable and self-contained.
- **FTS5 full-text search, not `LIKE '%x%'`.** FTS5 gives an inverted index and BM25
  relevance ranking — real search instead of a linear substring scan.
- **External-content FTS table + triggers.** The search index references the main table
  rather than duplicating text; triggers keep it in sync automatically.
- Learned behavior: FTS5 matches whole tokens (`index` ≠ `indexes`); prefix queries
  (`index*`) work, stemming is a future option.

### Stage 4 — Tools

- **Thin MCP layer over `db.py`.** Each tool validates input and delegates; no logic lives
  in the protocol layer.
- **Per-call DB connections** to avoid SQLite threading/locking issues (a managed lifespan
  connection is a possible later optimization).
- **Pydantic `Field` constraints** on inputs, surfaced into the generated JSON schemas.
- **Clear messages for expected misses** ("No document found with id 999") rather than
  raising — more useful for an LLM to relay.

### Stage 5–6 — Resources & Prompts

- **Resources (`kb://documents`, `kb://documents/{id}`)** complement tools: same data,
  different control model — a tool is model-triggered, a resource is app/user-attached.
- **Two prompt styles on purpose:** `summarize_search` embeds live search results (data
  pulled in up front), while `find_related` is a pure instruction that tells the model to
  use the search tool. Demonstrates both ways primitives compose.
- Fixed a real bug: `from __future__ import annotations` broke `@mcp.prompt()` under the
  script-load path, because Pydantic re-evaluated stringized annotations without `Annotated`
  in scope. Removing that import resolved it.

### Stage 7 — Packaging, tests, docs

- **Entry point + full metadata** so the server installs as a console command.
- **12 tests on `db.py`** (pure logic, in-memory DB). The suite caught an ordering
  ambiguity in `list_documents` when timestamps tie — fixed with a deterministic
  `created_at DESC, id DESC`.
- **Separated what ships from what's in the repo:** tests, notes, lockfile, and build
  output stay in Git/local; only code + metadata + README + license go to PyPI.

### Deployment & distribution

- **Transport is stdio** — the server runs as a local subprocess launched by the host, so
  it needs **no deployment/hosting**. This matches how most MCP servers (filesystem, git,
  SQLite, etc.) actually work.
- **Distributed via PyPI**, not by cloning the repo. The name `mcp-knowledge-base` was
  already taken, so the package is published as **`sqlite-kb-mcp`** (distribution name may
  differ from the import package `mcp_knowledge_base`, like `scikit-learn` / `sklearn`).
- **Database location fixed before publishing:** the DB must not live inside the installed
  package (`site-packages` may be read-only, and bundling it would ship local data). It now
  defaults to a per-user data directory and is overridable via `KB_DB_PATH`.
- **Verified end-to-end:** `uvx sqlite-kb-mcp` installs from PyPI and runs; connected and
  used live through Kiro.

## Development

```bash
# clone, then:
uv sync                 # install deps (incl. dev group)
uv run pytest           # run the test suite
uv run mcp dev src/mcp_knowledge_base/server.py   # open the MCP Inspector
```

To run the server directly over stdio:

```bash
uv run sqlite-kb-mcp
```

## Notes and future work

- **Transport** — currently stdio (local subprocess). Streamable HTTP would make it
  deployable as a remote service; FastMCP supports it with a small change.
- **Search** — FTS5 matches whole tokens (`index` != `indexes`). Prefix queries (`index*`)
  work today; a Porter stemmer could be enabled for automatic stem matching.
- **Not implemented (by design)** — client-side primitives (sampling, elicitation, roots)
  and OAuth authorization, which are relevant mainly to remote/HTTP deployments.

## License

MIT
