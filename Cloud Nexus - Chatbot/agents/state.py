"""
agents/state.py

Shared state schema for the Cloud Nexus LangGraph workflow.

Why `QueryType` lives here (not in router.py)
----------------------------------------------
`query_type` is part of the state contract every node reads and writes,
so its valid values belong with the state definition. Defining it in
`router.py` instead would create a circular import the moment any other
module needs it: `router.py` already imports `AgentState` from this
file, so `state.py` importing `QueryType` back from `router.py` would
form an import cycle. Router, retrieval, response-generator, and graph
modules all import `QueryType` from here.

State lifecycle
----------------
Not every field is populated on every turn - LangGraph nodes return
partial dicts that get merged into state as the graph progresses:

    1. `messages`       - always present; the running conversation.
    2. `router_node`    -> sets `query_type`.
    3. `retrieval_agent`  -> sets `retrieved_docs` (only runs for
                             `QueryType.COMPANY_QUERY`).
    4. `response_generator` -> sets `final_response`.

Fields other than `messages` are declared `NotRequired` to reflect that
lifecycle accurately - code that reads them should use `state.get(...)`
with an explicit default (as the node implementations do), not
`state[...]` direct indexing.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, List, TypedDict

try:
    from typing import NotRequired  # Python 3.11+
except ImportError:  # pragma: no cover - Python < 3.11
    from typing_extensions import NotRequired

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class QueryType(str, Enum):
    """Supported routing destinations for the graph."""

    COMPANY_QUERY = "company_query"
    OUT_OF_SCOPE = "out_of_scope"


class AgentState(TypedDict):
    """State structure shared across all nodes in the LangGraph agent workflow."""

    # Conversation history. `add_messages` appends new messages instead of
    # overwriting the list, and is required on every turn.
    messages: Annotated[List[BaseMessage], add_messages]

    # Query classification set by router_node. Absent until routing runs.
    query_type: NotRequired[QueryType]

    # Documents retrieved from the vector store. Only set for
    # QueryType.COMPANY_QUERY turns; absent for out-of-scope turns.
    retrieved_docs: NotRequired[List[Document]]

    # Final generated response text, set by response_generator_node.
    final_response: NotRequired[str]