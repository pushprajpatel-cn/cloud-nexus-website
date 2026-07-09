"""
agents/retrieval_agent.py

Retrieval node for the Cloud Nexus LangGraph workflow.

This node sits between the router and the response generator:
    router -> retrieval_agent -> response_generator

Its only job is to take the user's query, run a similarity search
against the FAISS vector store, and put the results into
``state["retrieved_docs"]`` so the downstream response generator
can format and ground its answer on them.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from langchain_core.documents import Document

from agents.state import AgentState
from agents.reranker import Reranker
from agents.query_classifier import extract_metadata_filter
from agents.query_rewriter import rewrite_query
from vector_store.database import load_all_documents
from vector_store.bm25_store import BM25Store
from vector_store.hybrid_retriever import HybridRetriever
from config import settings
from config.settings import get_llm

logger = logging.getLogger(__name__)

# Initialize reranker once at module level
_reranker = Reranker()

# Initialize BM25 store and hybrid retriever at module level
_bm25_store = None
_hybrid_retriever = None


def invalidate_hybrid_retriever_cache() -> None:
    """Force rebuild of BM25/hybrid retriever after document ingest."""
    global _bm25_store, _hybrid_retriever
    _bm25_store = None
    _hybrid_retriever = None


def _get_hybrid_retriever() -> HybridRetriever:
    """Lazy initialization of BM25 store and hybrid retriever."""
    global _bm25_store, _hybrid_retriever
    if _hybrid_retriever is None:
        all_docs = load_all_documents()
        if all_docs:
            _bm25_store = BM25Store(all_docs)
            _hybrid_retriever = HybridRetriever(bm25_store=_bm25_store)
            logger.info("Hybrid retriever initialized with %d documents.", len(all_docs))
        else:
            logger.warning("No documents loaded for BM25 store. Hybrid retrieval will not work.")
    return _hybrid_retriever


# Number of top documents to retrieve per query (increased for reranker)
_DEFAULT_K = settings.RETRIEVAL_K


def _last_user_text(messages: list) -> str | None:
    """Extract the text content of the most recent user message."""
    if not messages:
        return None
    content = messages[-1].content
    if not isinstance(content, str) or not content.strip():
        return None
    return content.strip()


def retrieval_agent_node(state: AgentState) -> Dict[str, Any]:
    """
    Retrieval Agent node.

    Queries the FAISS vector store with the latest user message and
    returns the top-k most relevant documents via ``retrieved_docs``.
    If retrieval fails for any reason the node returns an empty list
    so the response generator can still produce a graceful
    "no information found" reply rather than crashing.
    """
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
        # Query rewriting for conversational follow-ups
        history = messages[:-1]  # Exclude the current query from history
        llm = get_llm(temperature=0.0)
        rewritten_query = rewrite_query(
            query=user_query,
            history=history,
            llm=llm,
        )
        
        # Use rewritten query for retrieval, but keep original for response generation
        retrieval_query = rewritten_query

        # Extract metadata filter from rewritten query
        metadata_filter = extract_metadata_filter(retrieval_query)
        if metadata_filter:
            logger.info("Applying metadata filter: %s", metadata_filter)

        # Get hybrid retriever
        hybrid_retriever = _get_hybrid_retriever()
        
        if hybrid_retriever is None:
            logger.warning("Hybrid retriever not available, falling back to empty results.")
            return {"retrieved_docs": []}

        # Use hybrid search with metadata filter
        raw_docs: List[Document] = hybrid_retriever.retrieve(
            query=retrieval_query,
            k=_DEFAULT_K,
            metadata_filter=metadata_filter,
        )

        logger.info(
            "Retrieved %d document(s) from hybrid search.",
            len(raw_docs),
        )

        # Apply reranker to get top-N most relevant documents
        retrieved_docs = _reranker.rerank(
            query=retrieval_query,
            documents=raw_docs,
            top_n=settings.RERANKER_TOP_N,
        )

        logger.info(
            "After reranking: %d document(s) (top rerank score: %s).",
            len(retrieved_docs),
            f"{retrieved_docs[0].metadata.get('rerank_score', 'N/A')}" if retrieved_docs else "N/A",
        )

        return {"retrieved_docs": retrieved_docs}

    except Exception:
        logger.exception("Error during vector store retrieval.")
        return {"retrieved_docs": []}