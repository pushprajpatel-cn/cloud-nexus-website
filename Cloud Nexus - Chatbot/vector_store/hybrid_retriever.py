"""
vector_store/hybrid_retriever.py

Combines FAISS (vector) and BM25 (keyword) retrieval using
Reciprocal Rank Fusion (RRF).

Why RRF instead of score interpolation?
  - Vector scores and BM25 scores are on different scales
  - RRF operates on *ranks*, not raw scores — robust to scale differences
  - No weight hyperparameter to tune (single k parameter, default 60)

Reference: Cormack et al. "Reciprocal rank fusion outperforms condorcet
and individual rank learning methods." SIGIR 2009.

Usage:
    retriever = HybridRetriever(faiss_db=db, bm25_store=bm25)
    results = retriever.retrieve(query="Who is the CTO?", k=20)
    # returns List[Document]
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Tuple, Dict

from langchain_core.documents import Document

logger = logging.getLogger(__name__)

# Reuse threads across requests — FAISS and BM25 are independent I/O/CPU work.
_SEARCH_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="hybrid_search")


def _reciprocal_rank_fusion(
    rankings: List[List[Tuple[Document, float]]],
    k: int = 60,
) -> List[Document]:
    """
    Merge multiple ranked lists of (Document, score) using RRF.

    Parameters
    ----------
    rankings : list of ranked result lists (each from one retriever)
    k        : RRF constant (default 60, per the original paper)

    Returns
    -------
    List[Document] sorted by descending fused RRF score, deduplicated
    by page_content.
    """
    rrf_scores: Dict[str, Tuple[float, Document]] = {}

    for ranked_list in rankings:
        for rank, (doc, _score) in enumerate(ranked_list, start=1):
            key = doc.page_content  # use content as identity
            rrf_contribution = 1.0 / (k + rank)
            if key in rrf_scores:
                rrf_scores[key] = (
                    rrf_scores[key][0] + rrf_contribution,
                    rrf_scores[key][1],
                )
            else:
                rrf_scores[key] = (rrf_contribution, doc)

    sorted_docs = sorted(rrf_scores.values(), key=lambda x: x[0], reverse=True)
    return [doc for _score, doc in sorted_docs]


class HybridRetriever:
    """
    Combines FAISS vector search and BM25 keyword search.

    Parameters
    ----------
    bm25_store: BM25Store instance built from the same document list
    """

    def __init__(self, bm25_store) -> None:
        self.bm25_store = bm25_store

    def retrieve(
        self,
        query: str,
        k: int = 20,
        metadata_filter: dict | None = None,
    ) -> List[Document]:
        """
        Retrieve top-k documents using hybrid RRF fusion.

        Parameters
        ----------
        query           : user query
        k               : final number of candidates to return
        metadata_filter : optional filter dict passed to FAISS filtered_search

        Returns
        -------
        List[Document] — unique, fused, not yet reranked.
        Pass this list to Reranker.rerank() in the next step.
        """
        from vector_store.database import filtered_search

        vector_future = _SEARCH_EXECUTOR.submit(
            filtered_search,
            query,
            k,
            metadata_filter,
        )
        bm25_future = _SEARCH_EXECUTOR.submit(self.bm25_store.search, query, k)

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
            len(vector_results), len(bm25_results), len(fused), min(k, len(fused)),
        )
        return fused[:k]
