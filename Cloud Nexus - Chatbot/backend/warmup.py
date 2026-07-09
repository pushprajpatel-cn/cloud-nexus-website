"""Preload ML models and the LangGraph workflow at startup to avoid cold-start latency."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def warmup_models() -> None:
    """Load embeddings, FAISS, reranker, hybrid retriever, and compile the graph once."""
    try:
        import torch

        cpu_count = os.cpu_count() or 4
        torch.set_num_threads(min(cpu_count, 4))
    except Exception:
        logger.debug("Could not configure torch thread count.", exc_info=True)

    logger.info("Warming up chatbot models...")

    from vector_store.database import get_embeddings, get_vector_store
    from agents.reranker import _load_backend
    from agents.retrieval_agent import _get_hybrid_retriever
    from agents.graph import get_chat_workflow

    get_embeddings()
    get_vector_store()
    _load_backend()
    _get_hybrid_retriever()
    get_chat_workflow()

    logger.info("Chatbot warmup complete.")
