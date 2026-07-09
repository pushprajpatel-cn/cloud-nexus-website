"""
agents/graph.py

Assembles the LangGraph workflow: router -> (retrieval_agent ->) response_generator.
"""

from __future__ import annotations

import logging
from typing import Literal

from langgraph.graph import END, StateGraph

from agents.response_generator import response_generator_node
from agents.retrieval_agent import retrieval_agent_node
from agents.router import QueryType, router_node
from agents.state import AgentState

logger = logging.getLogger(__name__)


def route_decision(state: AgentState) -> Literal["retrieval_agent", "response_generator"]:
    """Decide the next node based on the classified query_type."""
    query_type = state.get("query_type", QueryType.OUT_OF_SCOPE.value)
    if query_type == QueryType.COMPANY_QUERY.value:
        return "retrieval_agent"
    return "response_generator"


_cached_workflow = None


def get_chat_workflow():
    """Assemble and compile the LangGraph state graph (cached after first call)."""
    global _cached_workflow
    if _cached_workflow is not None:
        return _cached_workflow

    workflow = StateGraph(AgentState)

    workflow.add_node("router", router_node)
    workflow.add_node("retrieval_agent", retrieval_agent_node)
    workflow.add_node("response_generator", response_generator_node)

    workflow.set_entry_point("router")

    workflow.add_conditional_edges(
        "router",
        route_decision,
        {
            "retrieval_agent": "retrieval_agent",
            "response_generator": "response_generator",
        },
    )

    workflow.add_edge("retrieval_agent", "response_generator")
    workflow.add_edge("response_generator", END)

    _cached_workflow = workflow.compile()
    return _cached_workflow