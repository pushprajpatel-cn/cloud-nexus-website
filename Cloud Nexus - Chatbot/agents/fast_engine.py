"""
Fast chat engine — unified orchestrator optimized for sub-3s responses.

Pipeline stages (early exit at each):
  1. Router (regex fast-path, no LLM by default)
  2. Instant response (greetings / out-of-scope — zero LLM)
  3. Direct lookup (simple person/team facts — zero LLM)
  4. Hybrid retrieval (FAISS + BM25 RRF fusion)
  5. Groq generation (streaming or sync)
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Tuple

from langchain_core.messages import HumanMessage

from agents.conversation import is_conversational, try_instant_conversation
from agents.direct_lookup import try_direct_lookup
from agents.instant_responses import try_instant_response
from agents.query_classifier import extract_metadata_filter
from agents.response_generator import response_generator_node, stream_response_tokens
from agents.retrieval_agent import retrieval_agent_node
from agents.router import QueryType, router_node
from config import settings
from utils.embedding_context import get_request_query_embedding, request_embedding_scope

logger = logging.getLogger(__name__)

_PREP_EXECUTOR = ThreadPoolExecutor(max_workers=3, thread_name_prefix="fast_engine")


@contextmanager
def _timed(stage_times: Dict[str, float], name: str):
    start = time.perf_counter()
    yield
    stage_times[name] = round((time.perf_counter() - start) * 1000, 1)


def build_initial_state(query: str) -> Dict[str, Any]:
    return {"messages": [HumanMessage(content=query)]}


def _run_router_and_prep(query: str, state: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Parallel: router + metadata filter + query embedding."""
    meta_future = _PREP_EXECUTOR.submit(extract_metadata_filter, query)
    embed_future = _PREP_EXECUTOR.submit(get_request_query_embedding, query)
    router_result = router_node(state)
    return router_result, {
        "metadata_filter": meta_future.result(),
        "query_embedding": embed_future.result(),
    }


def _try_fast_paths(
    query: str,
    state: Dict[str, Any],
    stage_times: Dict[str, float],
) -> Dict[str, Any] | None:
    """Instant or direct-lookup answers — skip retrieval and LLM entirely."""
    query_type = state.get("query_type", QueryType.OUT_OF_SCOPE.value)

    with _timed(stage_times, "instant"):
        instant = try_instant_conversation(query)
        if instant is not None:
            state.update(instant)
            return state

        # Conversational but needs LLM — force out_of_scope and skip retrieval below.
        if is_conversational(query):
            state["query_type"] = QueryType.OUT_OF_SCOPE.value
            return None

        if query_type == QueryType.OUT_OF_SCOPE.value:
            instant = try_instant_response(query, query_type)
            if instant is not None:
                state.update(instant)
                return state

    if query_type == QueryType.COMPANY_QUERY.value and settings.DIRECT_LOOKUP_ENABLED:
        with _timed(stage_times, "direct_lookup"):
            direct = try_direct_lookup(query)
            if direct is not None:
                state.update(direct)
                return state

    return None


def run_chat_pipeline(
    query: str,
    query_embedding: list[float] | None = None,
) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """Full sync pipeline. Returns (state, stage_timings_ms)."""
    stage_times: Dict[str, float] = {}

    with request_embedding_scope(query, query_embedding):
        state = build_initial_state(query)

        with _timed(stage_times, "router"):
            router_result, prep = _run_router_and_prep(query, state)
        state.update(router_result)

        fast = _try_fast_paths(query, state, stage_times)
        if fast is not None:
            stage_times["total"] = round(sum(v for k, v in stage_times.items() if k != "total"), 1)
            logger.info("PERF fast_path %s", stage_times)
            return fast, stage_times

        effective_type = state.get("query_type", QueryType.OUT_OF_SCOPE.value)
        if effective_type == QueryType.COMPANY_QUERY.value:
            with _timed(stage_times, "retrieval"):
                state.update(
                    retrieval_agent_node(
                        state,
                        metadata_filter=prep["metadata_filter"],
                        query_embedding=prep["query_embedding"],
                    )
                )

        with _timed(stage_times, "response"):
            state.update(response_generator_node(state))

    stage_times["total"] = round(sum(v for k, v in stage_times.items() if k != "total"), 1)
    logger.info("PERF %s", stage_times)
    return state, stage_times


def prepare_state_for_streaming(
    query: str,
    query_embedding: list[float] | None = None,
) -> Tuple[Dict[str, Any], Dict[str, float], str]:
    """
    Run everything before token streaming.
    Returns (state, timings, phase) where phase is 'instant'|'direct'|'rag'.
    """
    stage_times: Dict[str, float] = {}

    with request_embedding_scope(query, query_embedding):
        state = build_initial_state(query)

        with _timed(stage_times, "router"):
            router_result, prep = _run_router_and_prep(query, state)
        state.update(router_result)
        state["_prep"] = prep  # stash for potential re-use

        fast = _try_fast_paths(query, state, stage_times)
        if fast is not None:
            phase = "direct" if fast.get("direct_lookup") else "instant"
            stage_times["total"] = round(sum(v for k, v in stage_times.items() if k != "total"), 1)
            logger.info("PERF fast_path %s phase=%s", stage_times, phase)
            return fast, stage_times, phase

        effective_type = state.get("query_type", QueryType.OUT_OF_SCOPE.value)
        if effective_type == QueryType.COMPANY_QUERY.value:
            with _timed(stage_times, "retrieval"):
                state.update(
                    retrieval_agent_node(
                        state,
                        metadata_filter=prep["metadata_filter"],
                        query_embedding=prep["query_embedding"],
                    )
                )

    phase = "conversation" if is_conversational(query) else "rag"
    return state, stage_times, phase


def stream_prepared_response(state: Dict[str, Any]) -> Iterator[str]:
    """Yield LLM tokens, or the full instant/direct answer as a single chunk."""
    if state.get("instant"):
        answer = state.get("final_response", "")
        if answer:
            yield answer
        return
    yield from stream_response_tokens(state)
