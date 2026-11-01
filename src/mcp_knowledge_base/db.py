"""Data layer: SQLite + FTS5. Knows nothing about MCP."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def _default_db_path() -> Path:
    """User-writable DB path. Override with the KB_DB_PATH env var.

    Never stored inside the installed package (site-packages may be read-only).
    """
    override = os.environ.get("KB_DB_PATH")
    if override:
        return Path(override)
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    data_dir = base / "sqlite-kb-mcp"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "knowledge.db"


DB_PATH = _default_db_path()


def _now() -> str:
    """Current UTC time as ISO-8601 text."""
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Open a connection with rows accessible by column name."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # rows behave like dicts
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create the documents table and its FTS5 search index."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            title      TEXT NOT NULL,
            content    TEXT NOT NULL,
            tags       TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        -- FTS5 index mirrors the searchable columns of `documents`.
        CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
            title, content, tags,
            content='documents',
            content_rowid='id'
        );

        -- Triggers keep the FTS index in sync with the table.
        CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
            INSERT INTO documents_fts(rowid, title, content, tags)
            VALUES (new.id, new.title, new.content, new.tags);
        END;

        CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
            INSERT INTO documents_fts(documents_fts, rowid, title, content, tags)
            VALUES ('delete', old.id, old.title, old.content, old.tags);
        END;

        CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
            INSERT INTO documents_fts(documents_fts, rowid, title, content, tags)
            VALUES ('delete', old.id, old.title, old.content, old.tags);
            INSERT INTO documents_fts(rowid, title, content, tags)
            VALUES (new.id, new.title, new.content, new.tags);
        END;
        """
    )
    conn.commit()


def add_document(
    conn: sqlite3.Connection, title: str, content: str, tags: str = ""
) -> int:
    """Insert a document and return its new id."""
    now = _now()
    cur = conn.execute(
        "INSERT INTO documents (title, content, tags, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (title, content, tags, now, now),
    )
    conn.commit()
    return int(cur.lastrowid)


def get_document(conn: sqlite3.Connection, doc_id: int) -> dict | None:
    """Fetch one document by id, or None if missing."""
    row = conn.execute(
        "SELECT * FROM documents WHERE id = ?", (doc_id,)
    ).fetchone()
    return dict(row) if row else None


def list_documents(conn: sqlite3.Connection) -> list[dict]:
    """Return all documents, newest first."""
    rows = conn.execute(
        "SELECT * FROM documents ORDER BY created_at DESC, id DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def search_documents(
    conn: sqlite3.Connection, query: str, limit: int = 10
) -> list[dict]:
    """Full-text search, ranked by relevance (BM25)."""
    rows = conn.execute(
        """
        SELECT d.*, bm25(documents_fts) AS score
        FROM documents_fts
        JOIN documents d ON d.id = documents_fts.rowid
        WHERE documents_fts MATCH ?
        ORDER BY score
        LIMIT ?
        """,
        (query, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def update_document(
    conn: sqlite3.Connection,
    doc_id: int,
    title: str | None = None,
    content: str | None = None,
    tags: str | None = None,
) -> bool:
    """Update provided fields of a document. Returns True if it existed."""
    existing = get_document(conn, doc_id)
    if existing is None:
        return False
    conn.execute(
        "UPDATE documents SET title = ?, content = ?, tags = ?, updated_at = ? "
        "WHERE id = ?",
        (
            title if title is not None else existing["title"],
            content if content is not None else existing["content"],
            tags if tags is not None else existing["tags"],
            _now(),
            doc_id,
        ),
    )
    conn.commit()
    return True


def delete_document(conn: sqlite3.Connection, doc_id: int) -> bool:
    """Delete a document. Returns True if a row was removed."""
    cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    return cur.rowcount > 0
