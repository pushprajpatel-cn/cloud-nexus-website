"""
Pre-built lookup index management.

Loads FAISS vectors, document corpus, and BM25 keyword index from a
persistent lookup path at startup so retrieval never rebuilds embeddings
or re-tokenizes the full corpus on each request.
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import List

from langchain_core.documents import Document

from config import settings

logger = logging.getLogger(__name__)

_BM25_INDEX_FILENAME = "bm25_index.pkl"
_DOCUMENTS_FILENAME = "documents.pkl"


def get_lookup_index_path() -> Path:
    """Directory containing pre-built FAISS + document + BM25 lookup artifacts."""
    return Path(settings.LOOKUP_INDEX_PATH)


def get_documents_path() -> Path:
    return get_lookup_index_path() / _DOCUMENTS_FILENAME


def get_bm25_index_path() -> Path:
    return get_lookup_index_path() / _BM25_INDEX_FILENAME


def persist_bm25_lookup(bm25_store) -> None:
    """Serialize BM25 tokenized corpus for fast startup reload."""
    index_path = get_bm25_index_path()
    index_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "tokenized": bm25_store._tokenized,
        "doc_count": len(bm25_store._documents),
    }
    with open(index_path, "wb") as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    logger.info("Persisted BM25 lookup index (%d docs) to %s", payload["doc_count"], index_path)


def load_bm25_lookup(documents: List[Document]):
    """
    Rehydrate BM25 from a persisted lookup index when available.

    Returns a BM25Store instance, or None if the lookup file is missing or stale.
    """
    index_path = get_bm25_index_path()
    if not index_path.exists():
        return None

    try:
        with open(index_path, "rb") as f:
            payload = pickle.load(f)

        if payload.get("doc_count") != len(documents):
            logger.warning(
                "BM25 lookup index doc count mismatch (%d vs %d); rebuilding.",
                payload.get("doc_count"),
                len(documents),
            )
            return None

        from vector_store.bm25_store import BM25Store

        return BM25Store.from_tokenized(documents, payload["tokenized"])
    except Exception:
        logger.exception("Failed to load BM25 lookup index; will rebuild.")
        return None


def ensure_lookup_index(bm25_store) -> None:
    """Persist BM25 lookup artifacts after a fresh build."""
    persist_bm25_lookup(bm25_store)
