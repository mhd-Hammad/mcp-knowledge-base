# MCP Learning Notes

Short highlights only. Running reference as we build.

---

## Setup

- `uv` = Python project manager (not an acronym). Released Feb 15, 2024 by Astral.
- `uv init` → project files + git, **zero** third-party packages. `.venv` created lazily.
- `uv add <pkg>` → installs + updates `pyproject.toml` + `uv.lock` (3-way sync).
- Project named `mcp-knowledge-base` (folder name `mcp` doesn't matter).
- SDK pinned to **mcp 1.x (1.30.0)** → uses `FastMCP`. (2.x renamed it to `MCPServer`, sparse docs.)
- `mcp[cli]` extra installed → gives MCP Inspector for testing.

---

## MCP = Model Context Protocol

- A **protocol** (not a language). JSON-RPC 2.0 over a transport (stdio or HTTP).
- Official SDKs: Python, TypeScript (reference), etc.
- SDK does the plumbing (handshake, JSON-RPC, schema gen); you write plain functions.

---

## Layer 1: The three parties

- **Host** = AI app the human uses (Kiro, Claude Desktop). Holds the LLM, decides when to call tools.
- **Client** = connector inside the host. One client per server. Speaks protocol 1:1.
- **Server** = **what you build.** Exposes capabilities. Knows nothing about the LLM.
- Key idea: server is **decoupled from the AI**. Same server works with any host.
- Analogy: "USB-C for AI" — you build the device, any host plugs in.

---

## Layer 2: The three primitives (what a server exposes)

- **Tool** = action/verb. Has side effects. **Model**-controlled (LLM decides to call). ~FastAPI POST.
- **Resource** = read-only data/noun, identified by a **URI** (`kb://documents/42`). **App**-controlled. ~FastAPI GET.
- **Prompt** = reusable template. **User**-controlled (slash command / menu). MCP-specific.

Memory hook — who controls it:
| Primitive | Control |
|-----------|---------|
| Tool      | Model   |
| Resource  | App     |
| Prompt    | User    |

Our KB server will use all three:
- Tools: add/search/get/delete_document
- Resources: `kb://documents`, `kb://documents/{id}`
- Prompts: summarize_search, find_related

---

## Layer 2b: Purpose + who uses each

Two "who"s: who **triggers** it vs who **consumes** it (consumer is always the model).

- **Tool** — purpose: let AI *act* / fetch live data (gives LLM hands).
  - Triggered by: **model** (autonomously mid-chat). Consumed by: model.
- **Resource** — purpose: feed *read-only data* as context (by URI).
  - Triggered by: **app/user** (app UI attaches it). Consumed by: model.
- **Prompt** — purpose: reusable *instruction templates* (saved recipes).
  - Triggered by: **user** (slash command/menu). Consumed by: model.

Memory hook:
- Tool = model's hands (model decides)
- Resource = library book (app/user hands it over)
- Prompt = saved recipe (user picks)

Differentiator = **who triggers**, since the model always consumes.

---

## Layer 3: How messages travel (the protocol on the wire)

**Format = JSON-RPC 2.0.** Three shapes:
- **Request**: `{jsonrpc, id, method, params}` — expects a reply.
- **Response**: `{jsonrpc, id, result}` OR `{..., error}` — matched to request by `id`.
- **Notification**: `{jsonrpc, method}` — **no `id`** = no reply (fire-and-forget).

**Handshake (`initialize`)** — required opening ritual, 3 beats:
1. Client → `initialize` (protocol version + its capabilities).
2. Server → result (version + capabilities + name).
3. Client → `notifications/initialized` (one-way "ready").
= capability negotiation before any real work.

**Tool lifecycle (after init):**
- `tools/list` → returns each tool's **name + description + inputSchema**
  (description from docstring, inputSchema from type hints — FastMCP generates both).
- `tools/call` → `params:{name, arguments}` → server runs your function → returns `content` blocks (e.g. text).

**Big realization:** building a server = writing the functions behind `tools/list` / `tools/call` (+ resource/prompt equivalents). SDK does handshake, framing, schema gen.
