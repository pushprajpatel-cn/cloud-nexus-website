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
        self._metadata_index = self._build_metadata_index(documents)
        logger.info("BM25Store: indexed %d documents.", len(documents))

    @classmethod
    def from_tokenized(cls, documents: List[Document], tokenized: List[List[str]]) -> "BM25Store":
        """Rehydrate from a persisted lookup index without re-tokenizing."""
        store = cls.__new__(cls)
        store._documents = documents
        store._tokenized = tokenized
        store._bm25 = BM25Okapi(tokenized)
        store._metadata_index = store._build_metadata_index(documents)
        logger.info("BM25Store: loaded %d documents from lookup index.", len(documents))
        return store

    @staticmethod
    def _build_metadata_index(documents: List[Document]) -> dict[tuple, list[int]]:
        """Map metadata key/value pairs to document indices for filtered search."""
        index: dict[tuple, list[int]] = {}
        for i, doc in enumerate(documents):
            meta = doc.metadata or {}
            for key, value in meta.items():
                if isinstance(value, list):
                    for item in value:
                        if isinstance(item, str):
                            index.setdefault((key, item.lower()), []).append(i)
                        elif isinstance(item, (int, float, bool)):
                            index.setdefault((key, item), []).append(i)
                elif isinstance(value, str):
                    index.setdefault((key, value.lower()), []).append(i)
                elif isinstance(value, (int, float, bool)):
                    index.setdefault((key, value), []).append(i)
        return index

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Simple whitespace + lowercase tokenisation. Extend if needed."""
        return text.lower().split()

    def _candidate_indices(self, metadata_filter: dict | None) -> list[int] | None:
        """Return document indices matching metadata_filter, or None for full corpus."""
        if not metadata_filter:
            return None

        candidate_sets: list[set[int]] = []
        for key, value in metadata_filter.items():
            lookup_val = value.lower() if isinstance(value, str) else value
            indices = self._metadata_index.get((key, lookup_val))
            if not indices:
                return []
            candidate_sets.append(set(indices))

        if not candidate_sets:
            return None

        result = candidate_sets[0]
        for s in candidate_sets[1:]:
            result &= s
        return sorted(result)

    def search(
        self,
        query: str,
        k: int = 20,
        metadata_filter: dict | None = None,
    ) -> List[Tuple[Document, float]]:
        """
        Return top-k documents by BM25 score.

        Parameters
        ----------
        query : raw query string
        k     : number of results
        metadata_filter : optional metadata equality filter (scores only matching docs)

        Returns
        -------
        List of (Document, normalised_score) sorted descending.
        Scores are normalised to [0, 1] using the max score in the result set.
        Returns empty list if all scores are zero (no keyword overlap).
        """
        tokenized_query = self._tokenize(query)
        candidate_indices = self._candidate_indices(metadata_filter)
        all_scores = self._bm25.get_scores(tokenized_query)

        if candidate_indices is not None:
            if not candidate_indices:
                return []
            raw_scores = np.array([all_scores[i] for i in candidate_indices], dtype=np.float32)
            doc_indices = candidate_indices
        else:
            raw_scores = all_scores
            doc_indices = list(range(len(all_scores)))

        if len(raw_scores) == 0:
            return []

        max_score = float(np.max(raw_scores))
        if max_score == 0.0:
            return []

        k = min(k, len(raw_scores))
        top_positions = np.argpartition(raw_scores, -k)[-k:]
        top_positions = top_positions[np.argsort(raw_scores[top_positions])[::-1]]

        return [
            (self._documents[doc_indices[i]], float(raw_scores[i]) / max_score)
            for i in top_positions
            if raw_scores[i] > 0
        ]
