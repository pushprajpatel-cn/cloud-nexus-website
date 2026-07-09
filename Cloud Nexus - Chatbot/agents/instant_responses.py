"""Zero-LLM instant responses for greetings, social, and out-of-scope queries."""

from __future__ import annotations

import re
from typing import Any

from agents.conversation import (
    classify_conversation,
    is_conversational,
    try_instant_conversation,
)

# Re-export for callers that import classify_instant / patterns from here.
_GREETING = re.compile(
    r"^\s*(hi|hello|hey|hiya|yo|good\s?(morning|afternoon|evening|night))(?:\s+there)?[\s!.,]*$",
    re.IGNORECASE,
)

_OUT_OF_SCOPE = (
    "I'm a Cloud Nexus company assistant, so I can only help with topics related to "
    "our team, policies, services, and operations. Try asking about someone on the team "
    "or a company policy!"
)


def classify_instant(query: str) -> str | None:
    """Return instant response category, or None if LLM/RAG is needed."""
    return classify_conversation(query)


def try_instant_response(query: str, query_type: str) -> dict[str, Any] | None:
    """
    Return a fully-formed response dict if this query can be answered instantly.
    Returns None when the pipeline should continue to the conversational LLM or RAG.
    """
    instant = try_instant_conversation(query)
    if instant is not None:
        return instant

    # Conversational messages that need a tailored LLM reply — do not refuse here.
    if is_conversational(query):
        return None

    if query_type != "out_of_scope":
        return None

    # Genuine off-topic knowledge request — polite decline without LLM for speed.
    return {
        "final_response": _OUT_OF_SCOPE,
        "query_type": "out_of_scope",
        "retrieved_docs": [],
        "follow_up": None,
        "source_labels": [],
        "instant": True,
    }
