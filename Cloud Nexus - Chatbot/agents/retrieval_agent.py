"""
agents/retrieval_agent.py

Retrieval node: hybrid FAISS + BM25 search with RRF fusion (no cross-encoder reranker).
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List

from agents.query_classifier import extract_metadata_filter
from agents.query_rewriter import rewrite_query, _needs_rewriting
from agents.state import AgentState
from config import settings
from utils.embedding_context import get_request_query_embedding
from utils.retrieval_cache import lookup_retrieval, store_retrieval
from vector_store.bm25_store import BM25Store
from vector_store.database import load_all_documents
from vector_store.hybrid_retriever import HybridRetriever
from vector_store.lookup_index import ensure_lookup_index, load_bm25_lookup

logger = logging.getLogger(__name__)

_bm25_store = None
_hybrid_retriever = None

_PREP_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="retrieval_prep")


def invalidate_hybrid_retriever_cache() -> None:
    """Force rebuild of BM25/hybrid retriever after document ingest."""
    global _bm25_store, _hybrid_retriever
    _bm25_store = None
    _hybrid_retriever = None


def _get_hybrid_retriever() -> HybridRetriever:
    """Lazy initialization of BM25 store and hybrid retriever from lookup index."""
    global _bm25_store, _hybrid_retriever
    if _hybrid_retriever is None:
        all_docs = load_all_documents()
        if all_docs:
            _bm25_store = load_bm25_lookup(all_docs)
            if _bm25_store is None:
                _bm25_store = BM25Store(all_docs)
                ensure_lookup_index(_bm25_store)
            _hybrid_retriever = HybridRetriever(bm25_store=_bm25_store)
            logger.info("Hybrid retriever initialized with %d documents.", len(all_docs))
        else:
            logger.warning("No documents loaded for BM25 store. Hybrid retrieval will not work.")
    return _hybrid_retriever


def _last_user_text(messages: list) -> str | None:
    if not messages:
        return None
    content = messages[-1].content
    if not isinstance(content, str) or not content.strip():
        return None
    return content.strip()


def _prepare_retrieval_query(
    user_query: str,
    history: list,
    metadata_filter: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    if not history or not _needs_rewriting(user_query):
        return user_query, metadata_filter or extract_metadata_filter(user_query)

    rewrite_future = _PREP_EXECUTOR.submit(rewrite_query, user_query, history, None)
    rewritten_query = rewrite_future.result()

    retrieval_query = rewritten_query
    if rewritten_query.strip().lower() != user_query.strip().lower():
        metadata_filter = extract_metadata_filter(retrieval_query)
    elif metadata_filter is None:
        metadata_filter = extract_metadata_filter(user_query)

    return retrieval_query, metadata_filter


def retrieval_agent_node(
    state: AgentState,
    metadata_filter: dict[str, Any] | None = None,
    query_embedding: list[float] | None = None,
) -> Dict[str, Any]:
    """Run hybrid retrieval and return top documents for the response generator."""
    stage_times: Dict[str, float] = {}
    total_start = time.perf_counter()

    messages = state.get("messages", [])
    user_query = _last_user_text(messages)

    if not user_query:
        logger.warning("Retrieval agent called but no user query found in state.")
        return {"retrieved_docs": []}

    logger.info(
        "Retrieval agent querying vector store | query preview: '%s'",
        user_query[:120] + ("..." if len(user_query) > 120 else ""),
    )

    try:
        prep_start = time.perf_counter()
        history = messages[:-1]
        retrieval_query, metadata_filter = _prepare_retrieval_query(
            user_query, history, metadata_filter
        )
        stage_times["prep"] = round((time.perf_counter() - prep_start) * 1000, 1)

        if metadata_filter:
            logger.info("Applying metadata filter: %s", metadata_filter)

        if query_embedding is None or retrieval_query.strip().lower() != user_query.strip().lower():
            query_embedding = get_request_query_embedding(retrieval_query)

        cached_docs = lookup_retrieval(query_embedding, metadata_filter)
        if cached_docs is not None:
            stage_times["cache_hit"] = True
            stage_times["total"] = round((time.perf_counter() - total_start) * 1000, 1)
            logger.info("PERF retrieval %s", stage_times)
            return {"retrieved_docs": cached_docs}

        hybrid_retriever = _get_hybrid_retriever()
        if hybrid_retriever is None:
            logger.warning("Hybrid retriever not available, falling back to empty results.")
            return {"retrieved_docs": []}

        search_start = time.perf_counter()
        retrieved_docs: List = hybrid_retriever.retrieve(
            query=retrieval_query,
            top_n=settings.RETRIEVAL_TOP_N,
            candidate_k=settings.RETRIEVAL_CANDIDATES,
            metadata_filter=metadata_filter,
            query_embedding=query_embedding,
        )
        stage_times["hybrid_search"] = round((time.perf_counter() - search_start) * 1000, 1)

        store_retrieval(query_embedding, metadata_filter, retrieved_docs)

        stage_times["total"] = round((time.perf_counter() - total_start) * 1000, 1)
        top_score = (
            retrieved_docs[0].metadata.get("fusion_score", "N/A")
            if retrieved_docs
            else "N/A"
        )
        logger.info(
            "Retrieved %d document(s) via hybrid RRF (top fusion score: %s). PERF retrieval %s",
            len(retrieved_docs),
            top_score,
            stage_times,
        )

        return {"retrieved_docs": retrieved_docs}

    except Exception:
        logger.exception("Error during vector store retrieval.")
        return {"retrieved_docs": []}
