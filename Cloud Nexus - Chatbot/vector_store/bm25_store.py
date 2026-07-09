"""
vector_store/bm25_store.py

Thin wrapper around rank_bm25.BM25Okapi that works with LangChain Documents.

BM25 (Best Match 25) is a keyword-frequency retrieval algorithm.
It complements vector search by excelling at:
  - Exact name matches ("Yash Singh")
  - Policy codes, abbreviations ("PTO", "WFH")
  - Short, precise factual terms

The store is built in-memory from the same Document list used to build
the FAISS index. It does NOT persist to disk (fast to rebuild, ~10ms).

Usage:
    store = BM25Store(documents)
    results = store.search("Who is the CTO", k=10)
    # returns List[Tuple[Document, float]]  (float = normalised BM25 score 0-1)
"""

from __future__ import annotations

import logging
from typing import List, Tuple

import numpy as np
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


class BM25Store:
    """
    In-memory BM25 index over a list of LangChain Documents.

    Parameters
    ----------
    documents : list of Documents to index (same list as FAISS index)
    """

    def __init__(self, documents: List[Document]) -> None:
        self._documents = documents
        self._tokenized = [self._tokenize(doc.page_content) for doc in documents]
        self._bm25 = BM25Okapi(self._tokenized)
        logger.info("BM25Store: indexed %d documents.", len(documents))

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Simple whitespace + lowercase tokenisation. Extend if needed."""
        return text.lower().split()

    def search(self, query: str, k: int = 20) -> List[Tuple[Document, float]]:
        """
        Return top-k documents by BM25 score.

        Parameters
        ----------
        query : raw query string
        k     : number of results

        Returns
        -------
        List of (Document, normalised_score) sorted descending.
        Scores are normalised to [0, 1] using the max score in the result set.
        Returns empty list if all scores are zero (no keyword overlap).
        """
        tokenized_query = self._tokenize(query)
        raw_scores = self._bm25.get_scores(tokenized_query)

        if len(raw_scores) == 0:
            return []

        max_score = float(np.max(raw_scores))
        if max_score == 0.0:
            return []  # No keyword overlap at all

        k = min(k, len(raw_scores))
        top_indices = np.argpartition(raw_scores, -k)[-k:]
        top_indices = top_indices[np.argsort(raw_scores[top_indices])[::-1]]

        return [
            (self._documents[i], float(raw_scores[i]) / max_score)
            for i in top_indices
            if raw_scores[i] > 0
        ]
