"""
vector_store/hybrid_retriever.py

Combines FAISS (vector) and BM25 (keyword) retrieval using
Reciprocal Rank Fusion (RRF) — production replacement for cross-encoder reranking.

Over-fetches candidates from each retriever, fuses by rank, and returns the
top-N documents with fusion scores attached. For a small company corpus this
matches reranker quality without the 200–800ms cross-encoder latency.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Tuple, Dict

from langchain_core.documents import Document

logger = logging.getLogger(__name__)

_SEARCH_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="hybrid_search")


def _reciprocal_rank_fusion(
    rankings: List[List[Tuple[Document, float]]],
    k: int = 60,
) -> List[Tuple[Document, float]]:
    """
    Merge multiple ranked lists using RRF. Returns (Document, fusion_score) pairs
    sorted by descending fused score, deduplicated by page_content.
    """
    rrf_scores: Dict[str, Tuple[float, Document]] = {}

    for ranked_list in rankings:
        for rank, (doc, _score) in enumerate(ranked_list, start=1):
            key = doc.page_content
            rrf_contribution = 1.0 / (k + rank)
            if key in rrf_scores:
                rrf_scores[key] = (
                    rrf_scores[key][0] + rrf_contribution,
                    rrf_scores[key][1],
                )
            else:
                rrf_scores[key] = (rrf_contribution, doc)

    sorted_pairs = sorted(rrf_scores.values(), key=lambda x: x[0], reverse=True)
    return [(doc, score) for score, doc in sorted_pairs]


def _attach_fusion_score(doc: Document, fusion_score: float) -> Document:
    """Return a copy with fusion_score / score metadata for downstream formatting."""
    new_meta = {
        **(doc.metadata or {}),
        "fusion_score": round(fusion_score, 4),
        "score": round(fusion_score, 4),
    }
    return Document(page_content=doc.page_content, metadata=new_meta)


class HybridRetriever:
    """FAISS + BM25 hybrid retrieval with RRF fusion."""

    def __init__(self, bm25_store) -> None:
        self.bm25_store = bm25_store

    def retrieve(
        self,
        query: str,
        top_n: int = 5,
        candidate_k: int | None = None,
        metadata_filter: dict | None = None,
        query_embedding: list | None = None,
        *,
        k: int | None = None,
    ) -> List[Document]:
        """
        Retrieve top-N documents using hybrid RRF fusion.

        Parameters
        ----------
        query           : user query
        top_n           : final number of documents to return
        candidate_k     : candidates fetched per retriever before fusion
                          (defaults to max(top_n * 3, 15))
        metadata_filter : optional metadata filter for FAISS/BM25
        k               : deprecated alias for top_n (backward compatibility)
        """
        from vector_store.database import filtered_search

        if k is not None:
            top_n = k
        if candidate_k is None:
            candidate_k = max(top_n * 3, 15)

        vector_future = _SEARCH_EXECUTOR.submit(
            filtered_search,
            query,
            candidate_k,
            metadata_filter,
            query_embedding,
        )
        bm25_future = _SEARCH_EXECUTOR.submit(
            self.bm25_store.search, query, candidate_k, metadata_filter
        )

        vector_results: List[Tuple[Document, float]] = []
        bm25_results: List[Tuple[Document, float]] = []

        try:
            vector_results = vector_future.result()
        except Exception:
            logger.exception("FAISS retrieval failed.")

        try:
            bm25_results = bm25_future.result()
        except Exception:
            logger.exception("BM25 retrieval failed.")

        if not vector_results and not bm25_results:
            logger.warning("Both retrievers returned empty results for query: %s", query)
            return []

        fused = _reciprocal_rank_fusion([vector_results, bm25_results])
        logger.debug(
            "Hybrid retrieval: vector=%d, bm25=%d, fused=%d, returning=%d",
            len(vector_results),
            len(bm25_results),
            len(fused),
            min(top_n, len(fused)),
        )
        return [
            _attach_fusion_score(doc, score)
            for doc, score in fused[:top_n]
        ]
