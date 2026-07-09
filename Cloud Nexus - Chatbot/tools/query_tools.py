"""
tools/query_tools.py

LangChain tool exposing vector-store search over Cloud Nexus company
knowledge (employee directory, HR policy/processes, company profile,
and operations data such as holidays, shifts, and tech stacks).

Design notes
------------
* Search parameters (k, fetch_k) are **adaptive**, not fixed. A flat
  k=5 works for pointed questions ("What's the leave policy?") but
  silently drops results for broad ones ("List everyone on the
  DevOps team" - 11 people). Only the top 5 semantically-closest
  chunks would come back, with no error and no signal that anything
  was missing. Broad/enumerative queries are detected heuristically
  and given a much larger retrieval budget.
* MMR (Maximal Marginal Relevance) is kept as the core strategy rather
  than switching to plain similarity search - for a knowledge base
  with many similar records (e.g. many employee entries), avoiding a
  result set of 5 near-duplicate chunks matters more than pure top-k
  ranking, especially for list-style questions where diversity
  directly improves coverage.
* Transient vector-store/embedding errors are retried with backoff
  before falling back to an empty result, which the response
  generator already handles gracefully (NO_MATCHING_RECORDS_FOUND).
* The public tool signature intentionally stays single-argument
  (`query: str`) to match the existing call site in
  `retrieval_agent.py` (`search_company_knowledge.invoke(search_query)`).
  Metadata-filtered search is available as an internal helper
  (`_run_mmr_search(..., source_types=...)`) for future use once/if
  the ingestion pipeline tags documents with distinct `source_type`
  values per knowledge domain - see the note in the tool's docstring.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import List, Optional, Tuple

from langchain_core.documents import Document
from langchain_core.tools import tool
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from vector_store.database import get_vector_store

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
# Baseline retrieval budget for pointed, single-fact questions.
_DEFAULT_K = 5
_DEFAULT_FETCH_K = 20

# Wider budget for enumerative / "list everything" questions, where a
# small top-k silently drops most of the correct answer (e.g. an
# 11-person team roster won't fit in k=5).
_BROAD_K = 15
_BROAD_FETCH_K = 45

# MMR diversity knob: 0 = max diversity, 1 = pure relevance ranking.
_MMR_LAMBDA = 0.5

# Cap on characters embedded per query. Guards against the retrieval
# agent's follow-up contextualization (which can concatenate two
# turns) silently exceeding the embedding model's token limit.
_MAX_QUERY_CHARS = 2000

_BROAD_QUERY_PATTERN = re.compile(
    r"\b(list|all|every|each|entire|complete|how many|count of|everyone|all of)\b",
    re.IGNORECASE,
)

try:
    from groq import APIConnectionError, APIStatusError, RateLimitError

    _RETRYABLE_ERRORS: Tuple[type, ...] = (
        APIConnectionError,
        APIStatusError,
        RateLimitError,
        TimeoutError,
        ConnectionError,
    )
except ImportError:  # pragma: no cover - defensive fallback
    _RETRYABLE_ERRORS = (TimeoutError, ConnectionError)


# --------------------------------------------------------------------------
# Vector store access
# --------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _get_store():
    """
    Cache the vector store handle for the process lifetime. Harmless
    if `get_vector_store()` already caches internally; guards against
    a costly reload-from-disk on every single query if it doesn't.
    """
    return get_vector_store()


# --------------------------------------------------------------------------
# Query intent heuristics
# --------------------------------------------------------------------------
def _is_broad_query(query: str) -> bool:
    """Heuristic: does this look like an enumerative / 'list everything' ask?"""
    return bool(_BROAD_QUERY_PATTERN.search(query))


def _search_params(query: str) -> Tuple[int, int]:
    """Pick (k, fetch_k) based on whether the query looks broad or pointed."""
    if _is_broad_query(query):
        return _BROAD_K, _BROAD_FETCH_K
    return _DEFAULT_K, _DEFAULT_FETCH_K


# --------------------------------------------------------------------------
# Core search
# --------------------------------------------------------------------------
@retry(
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    wait=wait_exponential(multiplier=0.5, min=1, max=8),
    stop=stop_after_attempt(3),
    reraise=True,
)
def _run_mmr_search(
    query: str,
    k: int,
    fetch_k: int,
    source_types: Optional[List[str]] = None,
) -> List[Document]:
    """
    Run the MMR search itself, retrying on transient errors.

    `source_types` is accepted here (not on the public tool) so this
    can be reused directly by future callers - e.g. a smarter router
    that classifies a query into a knowledge domain - without changing
    the tool's public single-argument contract. Requires the
    underlying vector store's `filter` API to support exact-match
    metadata filtering (FAISS via LangChain does, on recent versions);
    adjust the `search_kwargs["filter"]` shape if your store differs.
    """
    db = _get_store()
    search_kwargs = {"k": k, "fetch_k": fetch_k, "lambda_mult": _MMR_LAMBDA}

    if source_types:
        search_kwargs["filter"] = (
            {"source_type": source_types[0]}
            if len(source_types) == 1
            else {"source_type": {"$in": source_types}}
        )

    return db.max_marginal_relevance_search(query, **search_kwargs)


# --------------------------------------------------------------------------
# Public tool
# --------------------------------------------------------------------------
@tool
def search_company_knowledge(query: str) -> List[Document]:
    """
    Searches the vector store for company knowledge (employees, HR
    policies and processes, company profile, and operations data such
    as holidays, shifts, and tech stacks) using semantic MMR search.

    Use this tool for ALL company-related queries.

    Note: retrieval breadth adapts automatically - enumerative queries
    ("list all...", "how many...", "everyone on...") get a
    significantly larger search budget than pointed single-fact
    questions, since a small top-k silently truncates roster-style
    answers otherwise.
    """
    query = (query or "").strip()
    if not query:
        logger.debug("Empty query passed to search_company_knowledge; skipping search.")
        return []

    if len(query) > _MAX_QUERY_CHARS:
        logger.debug("Query exceeds %d chars; truncating before embedding.", _MAX_QUERY_CHARS)
        query = query[:_MAX_QUERY_CHARS]

    k, fetch_k = _search_params(query)
    logger.info("Company knowledge MMR search | k=%d fetch_k=%d | query=%r", k, fetch_k, query)

    try:
        results = _run_mmr_search(query, k=k, fetch_k=fetch_k)
    except Exception:
        logger.exception("Vector search failed after retries; returning no results.")
        return []

    if not results:
        logger.warning("Vector search returned zero results for query: %r", query)
    else:
        logger.info("Vector search returned %d document chunk(s).", len(results))

    return results