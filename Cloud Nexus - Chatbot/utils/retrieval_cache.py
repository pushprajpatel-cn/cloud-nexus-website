"""Cache hybrid retrieval results keyed by query embedding + filter."""

from __future__ import annotations

import hashlib
import logging
import time
from typing import Any, Sequence

import numpy as np

from config.settings import RETRIEVAL_CACHE_MAX_ENTRIES, RETRIEVAL_CACHE_TTL_SECONDS

logger = logging.getLogger(__name__)

_entries: list[tuple[str, list[Any], float]] = []


def _cache_key(query_embedding: Sequence[float], metadata_filter: dict | None) -> str:
    emb_bytes = np.array(query_embedding, dtype=np.float32).tobytes()
    filter_repr = repr(sorted((metadata_filter or {}).items())).encode()
    return hashlib.md5(emb_bytes + filter_repr, usedforsecurity=False).hexdigest()


def lookup_retrieval(
    query_embedding: Sequence[float],
    metadata_filter: dict | None = None,
) -> list[Any] | None:
    """Return cached documents if a recent identical retrieval exists."""
    if not _entries:
        return None

    key = _cache_key(query_embedding, metadata_filter)
    now = time.time()

    for entry_key, docs, ts in reversed(_entries):
        if now - ts > RETRIEVAL_CACHE_TTL_SECONDS:
            continue
        if entry_key == key:
            logger.debug("Retrieval cache hit.")
            return docs

    return None


def store_retrieval(
    query_embedding: Sequence[float],
    metadata_filter: dict | None,
    documents: list[Any],
) -> None:
    """Store retrieval results for reuse on similar follow-up queries."""
    key = _cache_key(query_embedding, metadata_filter)
    _entries.append((key, documents, time.time()))
    if len(_entries) > RETRIEVAL_CACHE_MAX_ENTRIES:
        _entries.pop(0)


def invalidate_retrieval_cache() -> None:
    _entries.clear()
