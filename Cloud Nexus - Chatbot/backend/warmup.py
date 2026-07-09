"""Preload ML models at startup to avoid cold-start latency on first request."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def warmup_models() -> None:
    """Load embeddings, FAISS, and hybrid retriever once at startup."""
    try:
        import torch

        cpu_count = os.cpu_count() or 4
        torch.set_num_threads(min(cpu_count, 4))
    except Exception:
        logger.debug("Could not configure torch thread count.", exc_info=True)

    logger.info("Warming up chatbot models...")

    from vector_store.database import get_embeddings, get_vector_store
    from agents.retrieval_agent import _get_hybrid_retriever
    from agents.direct_lookup import _build_indexes
    from config.settings import get_llm, DIRECT_LOOKUP_ENABLED

    get_embeddings()
    get_vector_store()
    _get_hybrid_retriever()
    if DIRECT_LOOKUP_ENABLED:
        _build_indexes()

    try:
        from vector_store.database import filtered_search
        from utils.embedding_context import get_request_query_embedding

        probe = "warmup"
        probe_vec = get_embeddings().embed_query(probe)
        filtered_search(probe, k=1, query_embedding=probe_vec)
        get_request_query_embedding(probe)
        logger.info("Embedding and FAISS probe complete.")
    except Exception:
        logger.debug("Warmup probe skipped.", exc_info=True)

    try:
        get_llm(temperature=0.0, max_tokens=1)
    except Exception:
        logger.debug("Groq client warmup skipped.", exc_info=True)

    logger.info("Chatbot warmup complete.")
