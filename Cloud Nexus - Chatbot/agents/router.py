"""
agents/router.py

Query router node for the Cloud Nexus LangGraph workflow.

Responsibilities
-----------------
Classify the user's latest message into one of the supported
`QueryType` categories so the graph can decide whether to run the
retrieval + company-QA path, or fall back to a general / out-of-scope
handler.

Design notes
------------
* The Groq LLM client is created once per process (singleton) instead
  of on every invocation - re-creating a client per request adds
  latency and defeats connection reuse.
* Classification is requested as **structured output** (a Pydantic
  model) rather than parsed from a raw string. This removes the
  fragile `"company_query" in route` substring check, which could
  misclassify a response like "This is not a company_query."
* A tiny rule-based fast path handles obvious greetings/chit-chat
  without spending an LLM call - cheaper and faster for the most
  common "out of scope" traffic.
* Transient network / rate-limit errors are retried with exponential
  backoff before falling back to a safe default.
* Both a sync (`router_node`) and async (`arouter_node`) entry point
  are provided so this can be used in either a sync LangGraph or an
  async FastAPI request path without blocking the event loop.

Requirements
------------
Add to requirements.txt:
    tenacity>=8.2

Note: structured output relies on the underlying Groq model supporting
tool calling (e.g. llama-3.1/3.3/4 family models do). If you switch
`GROQ_MODEL_NAME` to a model without tool-calling support, structured
output will raise - in that case fall back to a plain prompt + string
parse instead of `with_structured_output`.
"""

from __future__ import annotations

import logging
import re
from enum import Enum
from functools import lru_cache
from typing import Any, Dict, List, Optional

from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config.settings import get_llm, ROUTER_SKIP_LLM
from agents.conversation import is_conversational
from agents.state import AgentState

logger = logging.getLogger(__name__)

# Narrow the retry to genuinely transient errors where possible. Falls back
# to common stdlib network errors if the groq SDK isn't importable directly
# (e.g. pinned versions that only expose errors via langchain_groq).
try:
    from groq import APIConnectionError, APIStatusError, RateLimitError

    _RETRYABLE_ERRORS: tuple[type[Exception], ...] = (
        APIConnectionError,
        APIStatusError,
        RateLimitError,
        TimeoutError,
    )
except ImportError:  # pragma: no cover - defensive fallback
    _RETRYABLE_ERRORS = (TimeoutError, ConnectionError)


# --------------------------------------------------------------------------
# Types
# --------------------------------------------------------------------------
class QueryType(str, Enum):
    """Supported routing destinations for the graph."""

    COMPANY_QUERY = "company_query"
    OUT_OF_SCOPE = "out_of_scope"


class RouteDecision(BaseModel):
    """Structured output contract for the classifier LLM call."""

    query_type: QueryType = Field(
        description=(
            "The single best category for the user's query: "
            "'company_query' for anything about the company, its people, "
            "policies, schedules, or tech stack; 'out_of_scope' for "
            "general knowledge, coding, math, or chit-chat."
        )
    )


# Max chars of the user query included in logs, to avoid dumping large or
# sensitive payloads into logs at a level that ships to production.
_LOG_PREVIEW_CHARS = 120

# Obvious chit-chat / greetings we can route without paying for an LLM call.
_GREETING_PATTERN = re.compile(
    r"^\s*(hi|hello|hey|thanks|thank you|bye|goodbye|"
    r"good (morning|evening|afternoon))[\s!.,]*$",
    re.IGNORECASE,
)

_OUT_OF_SCOPE_PATTERN = re.compile(
    r"\b(weather|stock price|news|sports|recipe|capital of|world cup|"
    r"write (a |me )?(poem|haiku|essay|code for)|solve this math)\b",
    re.IGNORECASE,
)

_COMPANY_PATTERN = re.compile(
    r"\b("
    r"who is|who's|who are|what is|how many|how much|tell me|list|describe|explain|"
    r"tell me about|contact|email|phone|team|department|role|"
    r"leave policy|vacation|benefits|holiday|shift|onboarding|process|policy|"
    r"service[s]?|offering|stack|cloud nexus|cloudnexus|employee|intern|hiring|career|"
    r"pricing|office hours|devops|beyonders|bda|cto|ceo|hr|wfh|pto|"
    r"where is|which team|can i|do we|does the|our company|company|nexus|"
    r"salary|work from home|calendar|schedule|reporting|manager|skill[s]?|"
    r"project[s]?|client[s]?|website|vision|mission|founder|job opening|opening[s]?"
    r")\b",
    re.IGNORECASE,
)

_SYSTEM_PROMPT = """You are a smart query router for Cloud Nexus, a corporate AI assistant.
Classify the user's query into exactly one category so it can be answered correctly.

1. company_query - anything about Cloud Nexus itself, including:
   - Employees and teams (e.g. "Who is Raj?", "List the DevOps engineers")
   - HR policies and processes (e.g. "What is the leave policy?", "Onboarding steps")
   - Company profile, services, vision, mission, case studies
   - Internal operations: holiday calendars, shift schedules, tech stacks

2. out_of_scope - anything NOT about the company, including:
   - General knowledge (e.g. "Capital of France?", "Who won the World Cup?")
   - Math, logic puzzles, or coding requests unrelated to the company
   - Greetings and general chit-chat ("Hi", "How are you?")

Examples:
Q: "How many optional holidays do I get in 2026?" -> company_query
Q: "Who is on the BDA team?" -> company_query
Q: "What's 15% of 240?" -> out_of_scope
Q: "Write a haiku about the ocean" -> out_of_scope

Use the classification tool to respond. Do not add commentary."""

_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", _SYSTEM_PROMPT),
        ("human", "{user_query}"),
    ]
)


# --------------------------------------------------------------------------
# LLM client (singleton)
# --------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _get_router_llm():
    """
    Wrap the shared Groq client with structured output for classification.
    `lru_cache` keeps this a process-wide singleton.
    """
    return get_llm(temperature=0.0).with_structured_output(RouteDecision)


def _extract_last_user_text(messages: List[BaseMessage]) -> Optional[str]:
    """Return the text content of the last message, or None if unusable."""
    if not messages:
        return None
    content = messages[-1].content
    if not isinstance(content, str) or not content.strip():
        return None
    return content.strip()


def _fast_path_classification(text: str) -> Optional[QueryType]:
    """
    Cheap, deterministic pre-classification for unambiguous queries.
    Returns None when the LLM should decide instead.
    """
    q = text.strip()
    if is_conversational(q) or _GREETING_PATTERN.match(q):
        return QueryType.OUT_OF_SCOPE
    if _OUT_OF_SCOPE_PATTERN.search(q):
        return QueryType.OUT_OF_SCOPE
    if _COMPANY_PATTERN.search(q):
        return QueryType.COMPANY_QUERY
    return None


def _log_preview(text: str) -> str:
    return text if len(text) <= _LOG_PREVIEW_CHARS else text[:_LOG_PREVIEW_CHARS] + "..."


@retry(
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    wait=wait_exponential(multiplier=0.2, min=0.2, max=4),
    stop=stop_after_attempt(2),
    reraise=True,
)
def _classify_with_llm(user_query: str) -> QueryType:
    """Call the Groq router LLM synchronously, retrying transient failures."""
    chain = _prompt | _get_router_llm()
    decision: RouteDecision = chain.invoke({"user_query": user_query})
    return decision.query_type


@retry(
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    wait=wait_exponential(multiplier=0.2, min=0.2, max=4),
    stop=stop_after_attempt(2),
    reraise=True,
)
async def _aclassify_with_llm(user_query: str) -> QueryType:
    """Call the Groq router LLM asynchronously, retrying transient failures."""
    chain = _prompt | _get_router_llm()
    decision: RouteDecision = await chain.ainvoke({"user_query": user_query})
    return decision.query_type


# --------------------------------------------------------------------------
# Public nodes
# --------------------------------------------------------------------------
def router_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node: classify the latest user message and attach
    `query_type` to the graph state.

    Always returns a dict with a valid `QueryType` value, even on
    failure, so downstream nodes never have to guard against missing
    or malformed routing info.
    """
    user_query = _extract_last_user_text(state.get("messages", []))

    if user_query is None:
        logger.warning("Router received no usable user message; defaulting to out_of_scope.")
        return {"query_type": QueryType.OUT_OF_SCOPE.value}

    logger.debug("Routing query: %r", _log_preview(user_query))

    fast_result = _fast_path_classification(user_query)
    if fast_result is not None:
        logger.info("Router fast-path matched: %s", fast_result.value)
        return {"query_type": fast_result.value}

    if ROUTER_SKIP_LLM:
        if is_conversational(user_query):
            logger.info("Router treating ambiguous query as out_of_scope (conversational).")
            return {"query_type": QueryType.OUT_OF_SCOPE.value}
        logger.info("Router defaulting ambiguous query to company_query (ROUTER_SKIP_LLM=true).")
        return {"query_type": QueryType.COMPANY_QUERY.value}

    try:
        route = _classify_with_llm(user_query)
        logger.info("Routed query to: %s", route.value)
        return {"query_type": route.value}
    except Exception:
        logger.exception("Router LLM classification failed after retries; defaulting to out_of_scope.")
        return {"query_type": QueryType.OUT_OF_SCOPE.value}


async def arouter_node(state: AgentState) -> Dict[str, Any]:
    """Async counterpart of `router_node` for async LangGraph / FastAPI paths."""
    user_query = _extract_last_user_text(state.get("messages", []))

    if user_query is None:
        logger.warning("Router received no usable user message; defaulting to out_of_scope.")
        return {"query_type": QueryType.OUT_OF_SCOPE.value}

    logger.debug("Routing query: %r", _log_preview(user_query))

    fast_result = _fast_path_classification(user_query)
    if fast_result is not None:
        logger.info("Router fast-path matched: %s", fast_result.value)
        return {"query_type": fast_result.value}

    if ROUTER_SKIP_LLM:
        if is_conversational(user_query):
            logger.info("Router treating ambiguous query as out_of_scope (conversational).")
            return {"query_type": QueryType.OUT_OF_SCOPE.value}
        logger.info("Router defaulting ambiguous query to company_query (ROUTER_SKIP_LLM=true).")
        return {"query_type": QueryType.COMPANY_QUERY.value}

    try:
        route = await _aclassify_with_llm(user_query)
        logger.info("Routed query to: %s", route.value)
        return {"query_type": route.value}
    except Exception:
        logger.exception("Router LLM classification failed after retries; defaulting to out_of_scope.")
        return {"query_type": QueryType.OUT_OF_SCOPE.value}