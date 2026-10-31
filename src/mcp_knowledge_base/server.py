"""MCP server: thin tool layer over the db.py knowledge base."""

from __future__ import annotations

import json
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from mcp_knowledge_base import db

mcp = FastMCP("knowledge-base")

# create tables once on load (idempotent)
with db.get_connection() as _conn:
    db.init_db(_conn)


@mcp.tool()
def add_document(
    title: Annotated[str, Field(min_length=1, description="Document title")],
    content: Annotated[str, Field(min_length=1, description="Document body")],
    tags: Annotated[str, Field(description="Comma-separated tags")] = "",
) -> dict:
    """Add a document to the knowledge base. Returns the new document."""
    with db.get_connection() as conn:
        doc_id = db.add_document(conn, title, content, tags)
        return db.get_document(conn, doc_id)


@mcp.tool()
def search_documents(
    query: Annotated[str, Field(min_length=1, description="Full-text search query")],
    limit: Annotated[int, Field(ge=1, le=50, description="Max results")] = 10,
) -> list[dict] | str:
    """Full-text search the knowledge base, ranked by relevance."""
    with db.get_connection() as conn:
        results = db.search_documents(conn, query, limit)
    if not results:
        return f"No documents matched '{query}'."
    return results


@mcp.tool()
def get_document(
    doc_id: Annotated[int, Field(ge=1, description="Document id")],
) -> dict | str:
    """Fetch a single document by its id."""
    with db.get_connection() as conn:
        doc = db.get_document(conn, doc_id)
    return doc if doc else f"No document found with id {doc_id}."


@mcp.tool()
def list_documents() -> list[dict] | str:
    """List all documents, newest first."""
    with db.get_connection() as conn:
        docs = db.list_documents(conn)
    return docs if docs else "The knowledge base is empty."


@mcp.tool()
def update_document(
    doc_id: Annotated[int, Field(ge=1, description="Document id to update")],
    title: Annotated[str | None, Field(min_length=1)] = None,
    content: Annotated[str | None, Field(min_length=1)] = None,
    tags: str | None = None,
) -> dict | str:
    """Update a document's fields. Only provided fields change."""
    with db.get_connection() as conn:
        ok = db.update_document(conn, doc_id, title, content, tags)
        if not ok:
            return f"No document found with id {doc_id}."
        return db.get_document(conn, doc_id)


@mcp.tool()
def delete_document(
    doc_id: Annotated[int, Field(ge=1, description="Document id to delete")],
) -> str:
    """Delete a document by its id."""
    with db.get_connection() as conn:
        ok = db.delete_document(conn, doc_id)
    return f"Deleted document {doc_id}." if ok else f"No document found with id {doc_id}."


# --- Resources: read-only data addressed by URI (app/user-controlled) ---


@mcp.resource("kb://documents")
def all_documents() -> str:
    """All documents in the knowledge base, as JSON."""
    with db.get_connection() as conn:
        docs = db.list_documents(conn)
    return json.dumps(docs, indent=2)


@mcp.resource("kb://documents/{doc_id}")
def one_document(doc_id: str) -> str:
    """A single document by id, as JSON. (URI params arrive as strings.)"""
    with db.get_connection() as conn:
        doc = db.get_document(conn, int(doc_id))
    if doc is None:
        return json.dumps({"error": f"No document found with id {doc_id}"})
    return json.dumps(doc, indent=2)


if __name__ == "__main__":
    mcp.run()  # stdio transport
