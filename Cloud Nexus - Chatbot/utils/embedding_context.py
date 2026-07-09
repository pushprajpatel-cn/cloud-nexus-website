"""Per-request query embedding — compute once per query text, reuse across cache + retrieval."""

from __future__ import annotations

import contextvars
from contextlib import contextmanager
from typing import Iterator, List

_query_text: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "query_text",
    default=None,
)
_query_embedding: contextvars.ContextVar[List[float] | None] = contextvars.ContextVar(
    "query_embedding",
    default=None,
)


def get_request_query_embedding(query: str) -> List[float]:
    """Return a cached embedding when the text matches, else compute and store it."""
    cached_text = _query_text.get()
    cached = _query_embedding.get()
    if cached is not None and cached_text == query:
        return cached

    from vector_store.database import get_embeddings

    vec = get_embeddings().embed_query(query)
    _query_text.set(query)
    _query_embedding.set(vec)
    return vec


def set_request_query_embedding(query: str, embedding: List[float]) -> None:
    _query_text.set(query)
    _query_embedding.set(embedding)


def clear_request_query_embedding() -> None:
    _query_text.set(None)
    _query_embedding.set(None)


@contextmanager
def request_embedding_scope(
    query: str,
    query_embedding: List[float] | None = None,
) -> Iterator[List[float]]:
    """Scope a single user turn; embeddings are keyed by exact query text."""
    clear_request_query_embedding()
    if query_embedding is not None:
        set_request_query_embedding(query, query_embedding)
        embedding = query_embedding
    else:
        embedding = get_request_query_embedding(query)
    try:
        yield embedding
    finally:
        clear_request_query_embedding()
