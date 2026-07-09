"""Unified response cache: exact-match (disk-backed) + semantic paraphrase matching."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from typing import Any, Literal, Sequence

import diskcache
import numpy as np

from config.settings import BASE_DIR, CACHE_TTL_SECONDS, SEMANTIC_SIMILARITY_THRESHOLD

logger = logging.getLogger(__name__)

CacheKind = Literal["exact", "semantic"]

(BASE_DIR / ".cache").mkdir(parents=True, exist_ok=True)
_exact_cache = diskcache.Cache(
    str(BASE_DIR / ".cache" / "responses"),
    size_limit=64 * 1024 * 1024,
)
_semantic_entries: list[tuple[np.ndarray, dict[str, Any], float]] = []
_MAX_SEMANTIC_ENTRIES = 500


def _exact_key(query: str, history_hash: str = "") -> str:
    normalized = f"{query.strip().lower()}:{history_hash}"
    return hashlib.md5(normalized.encode(), usedforsecurity=False).hexdigest()


def _normalize_embedding(vec: Sequence[float]) -> np.ndarray:
    arr = np.array(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0:
        arr /= norm
    return arr


def _embed_query_normalized(
    query: str,
    query_embedding: Sequence[float] | None = None,
) -> np.ndarray:
    if query_embedding is not None:
        return _normalize_embedding(query_embedding)

    from utils.embedding_context import get_request_query_embedding

    vec = get_request_query_embedding(query)
    return _normalize_embedding(vec)


def lookup_cache(
    query: str,
    history_hash: str = "",
    query_embedding: Sequence[float] | None = None,
) -> tuple[dict[str, Any], CacheKind] | tuple[None, None]:
    """Try exact match first, then semantic paraphrase match."""
    key = _exact_key(query, history_hash)
    exact = _exact_cache.get(key, default=None)
    if exact is not None:
        return exact, "exact"

    if not _semantic_entries:
        return None, None

    try:
        query_vec = _embed_query_normalized(query, query_embedding)
    except Exception:
        logger.exception("Semantic cache embedding failed.")
        return None, None

    best_sim = 0.0
    best_payload: dict[str, Any] | None = None
    now = time.time()

    for emb, payload, ts in _semantic_entries:
        if now - ts > CACHE_TTL_SECONDS:
            continue
        sim = float(np.dot(query_vec, emb))
        if sim > best_sim:
            best_sim = sim
            best_payload = payload

    if best_payload is not None and best_sim >= SEMANTIC_SIMILARITY_THRESHOLD:
        logger.info("Semantic cache hit (similarity=%.3f) for query preview: %r", best_sim, query[:60])
        return best_payload, "semantic"

    return None, None


def _store_cache_sync(
    query: str,
    value: dict[str, Any],
    history_hash: str = "",
    query_embedding: Sequence[float] | None = None,
) -> None:
    key = _exact_key(query, history_hash)
    _exact_cache.set(key, value, expire=CACHE_TTL_SECONDS)

    try:
        emb = _embed_query_normalized(query, query_embedding)
        _semantic_entries.append((emb, value, time.time()))
        if len(_semantic_entries) > _MAX_SEMANTIC_ENTRIES:
            _semantic_entries.pop(0)
    except Exception:
        logger.exception("Failed to store semantic cache entry.")


def store_cache(
    query: str,
    value: dict[str, Any],
    history_hash: str = "",
    *,
    query_embedding: Sequence[float] | None = None,
    background: bool = True,
) -> None:
    """Persist a response; semantic indexing can run in a background thread."""
    if background:
        threading.Thread(
            target=_store_cache_sync,
            args=(query, value, history_hash),
            kwargs={"query_embedding": query_embedding},
            daemon=True,
        ).start()
        return

    _store_cache_sync(query, value, history_hash, query_embedding=query_embedding)


def invalidate_all() -> None:
    _exact_cache.clear()
    _semantic_entries.clear()

    try:
        from vector_store.database import invalidate_retrieval_caches
        from utils.retrieval_cache import invalidate_retrieval_cache
        from agents.direct_lookup import invalidate_direct_lookup_cache

        invalidate_retrieval_caches()
        invalidate_retrieval_cache()
        invalidate_direct_lookup_cache()
    except ImportError:
        pass

# Backward-compatible aliases
def get_cached(query: str, history_hash: str = "") -> dict[str, Any] | None:
    result, _kind = lookup_cache(query, history_hash)
    return result


def set_cached(query: str, value: dict[str, Any], history_hash: str = "") -> None:
    store_cache(query, value, history_hash)
