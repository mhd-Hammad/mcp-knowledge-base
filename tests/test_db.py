"""Tests for the data layer (db.py) against an in-memory SQLite database."""

import pytest

from mcp_knowledge_base import db


@pytest.fixture
def conn():
    """A fresh in-memory database for each test."""
    c = db.get_connection(":memory:")
    db.init_db(c)
    yield c
    c.close()


def test_add_and_get(conn):
    doc_id = db.add_document(conn, "Title", "Body text", "a,b")
    doc = db.get_document(conn, doc_id)
    assert doc is not None
    assert doc["title"] == "Title"
    assert doc["content"] == "Body text"
    assert doc["tags"] == "a,b"
    assert doc["created_at"] == doc["updated_at"]


def test_get_missing_returns_none(conn):
    assert db.get_document(conn, 999) is None


def test_list_newest_first(conn):
    id1 = db.add_document(conn, "First", "one")
    id2 = db.add_document(conn, "Second", "two")
    docs = db.list_documents(conn)
    assert [d["id"] for d in docs] == [id2, id1]


def test_search_finds_match(conn):
    db.add_document(conn, "Postgres", "B-tree indexes for range queries", "db")
    db.add_document(conn, "Python", "List comprehensions are fast", "py")
    hits = db.search_documents(conn, "comprehensions")
    assert len(hits) == 1
    assert hits[0]["title"] == "Python"


def test_search_ranks_by_relevance(conn):
    db.add_document(conn, "search search", "search", "")
    db.add_document(conn, "other", "one mention of search here", "")
    hits = db.search_documents(conn, "search")
    assert len(hits) == 2
    # the doc with more matches should rank first
    assert hits[0]["title"] == "search search"


def test_search_whole_word_only(conn):
    """FTS5 matches whole tokens: 'index' != 'indexes'."""
    db.add_document(conn, "t", "B-tree indexes", "")
    assert db.search_documents(conn, "index") == []
    assert len(db.search_documents(conn, "indexes")) == 1
    # prefix query does match
    assert len(db.search_documents(conn, "index*")) == 1


def test_search_no_results(conn):
    db.add_document(conn, "t", "content", "")
    assert db.search_documents(conn, "nonexistent") == []


def test_update_changes_fields(conn):
    doc_id = db.add_document(conn, "Old", "old body", "x")
    ok = db.update_document(conn, doc_id, title="New", content="new body")
    assert ok is True
    doc = db.get_document(conn, doc_id)
    assert doc["title"] == "New"
    assert doc["content"] == "new body"
    assert doc["tags"] == "x"  # unchanged


def test_update_keeps_fts_in_sync(conn):
    doc_id = db.add_document(conn, "t", "apple", "")
    db.update_document(conn, doc_id, content="banana")
    assert db.search_documents(conn, "apple") == []
    assert len(db.search_documents(conn, "banana")) == 1


def test_update_missing_returns_false(conn):
    assert db.update_document(conn, 999, title="x") is False


def test_delete_removes_and_syncs_fts(conn):
    doc_id = db.add_document(conn, "t", "findme", "")
    assert db.delete_document(conn, doc_id) is True
    assert db.get_document(conn, doc_id) is None
    assert db.search_documents(conn, "findme") == []


def test_delete_missing_returns_false(conn):
    assert db.delete_document(conn, 999) is False
