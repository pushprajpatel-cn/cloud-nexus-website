"""Chat pipeline orchestration with per-stage timing."""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Tuple

from langchain_core.messages import HumanMessage

from agents.response_generator import response_generator_node, stream_response_tokens
from agents.retrieval_agent import retrieval_agent_node
from agents.router import QueryType, router_node

logger = logging.getLogger(__name__)


@contextmanager
def _timed(stage_times: Dict[str, float], name: str):
    start = time.perf_counter()
    yield
    stage_times[name] = round((time.perf_counter() - start) * 1000, 1)


def build_initial_state(query: str) -> Dict[str, Any]:
    return {"messages": [HumanMessage(content=query)]}


def run_chat_pipeline(query: str) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """Run the full sync pipeline and return final state plus stage timings (ms)."""
    stage_times: Dict[str, float] = {}
    state = build_initial_state(query)

    with _timed(stage_times, "router"):
        state.update(router_node(state))

    if state.get("query_type") == QueryType.COMPANY_QUERY.value:
        with _timed(stage_times, "retrieval"):
            state.update(retrieval_agent_node(state))

    with _timed(stage_times, "response"):
        state.update(response_generator_node(state))

    stage_times["total"] = round(sum(stage_times.values()), 1)
    logger.info("PERF %s", stage_times)
    return state, stage_times


def prepare_state_for_streaming(query: str) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """Run router and retrieval; response tokens are streamed separately."""
    stage_times: Dict[str, float] = {}
    state = build_initial_state(query)

    with _timed(stage_times, "router"):
        state.update(router_node(state))

    if state.get("query_type") == QueryType.COMPANY_QUERY.value:
        with _timed(stage_times, "retrieval"):
            state.update(retrieval_agent_node(state))

    return state, stage_times


def stream_prepared_response(state: Dict[str, Any]) -> Iterator[str]:
    """Yield LLM tokens for a state prepared by prepare_state_for_streaming."""
    yield from stream_response_tokens(state)
