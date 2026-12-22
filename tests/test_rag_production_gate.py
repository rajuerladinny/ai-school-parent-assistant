"""Unpatched optional vector dependencies must not run in production."""
from app import rag


def test_rag_disabled_in_production_even_with_cached_collection(monkeypatch):
    monkeypatch.setenv("SCHOOL_ENV", "production")
    monkeypatch.setenv("RAG_AUTO_LOAD", "1")
    monkeypatch.setattr(rag, "_collection", object())
    assert rag.enabled() is False
    assert rag.rebuild([{"id": "example", "text": "private school data"}]) is False
    assert rag.search("private school data", school_id=1) == []


def test_rag_production_gate_does_not_import_chromadb(monkeypatch):
    monkeypatch.setenv("SCHOOL_ENV", "production")
    monkeypatch.setenv("RAG_AUTO_LOAD", "1")
    monkeypatch.setattr(rag, "_collection", None)
    monkeypatch.setattr(rag, "_model", None)
    assert rag.enabled() is False


def test_offline_mode_prevents_automatic_embeddings(monkeypatch):
    from unittest.mock import Mock
    monkeypatch.setenv("SCHOOL_ENV", "test")
    monkeypatch.setenv("RAG_AUTO_LOAD", "0")
    monkeypatch.setattr(rag, "_collection", None)
    embedder = Mock()
    monkeypatch.setattr(rag, "_embedder", embedder)
    assert not rag.enabled()
    embedder.assert_not_called()
