"""
agents/query_rewriter.py

Rewrites a follow-up question into a self-contained query using
recent conversation history.

Uses fast rule-based entity substitution first (no LLM latency).
LLM rewriting is skipped in production for sub-5s response targets.

Examples:
  History: "Who is Yash Singh?"  →  Bot answered about CTO
  Follow-up: "What are his skills?"
  Rewritten: "What are Yash Singh's key skills?"
"""

from __future__ import annotations

import re
import logging
from typing import List

from langchain_core.messages import BaseMessage

logger = logging.getLogger(__name__)

# Patterns that suggest a follow-up requiring rewriting
_PRONOUN_PATTERN = re.compile(
    r"\b(he|she|they|his|her|their|it|its|this person|that person|"
    r"the same|same person|them|him|who else|what else|also|too)\b",
    re.IGNORECASE,
)

# Title-case multi-word names (e.g. "Yash Singh", "Cloud Nexus")
_ENTITY_PATTERN = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")

# Common false positives to ignore when extracting entities from history
_ENTITY_STOPWORDS = frozenset({
    "Cloud Nexus", "Human Resources", "Follow Up", "Team Directory",
    "Knowledge Base", "Internal Document", "Company Document",
})


def _needs_rewriting(query: str) -> bool:
    """Return True if the query contains pronouns or implicit references."""
    return bool(_PRONOUN_PATTERN.search(query))


def _extract_last_entity(history: List[BaseMessage]) -> str | None:
    """Find the most recently mentioned person/entity name in conversation history."""
    for msg in reversed(history):
        content = getattr(msg, "content", "")
        if not isinstance(content, str):
            continue
        for match in _ENTITY_PATTERN.finditer(content):
            entity = match.group(1).strip()
            if entity not in _ENTITY_STOPWORDS and len(entity) > 3:
                return entity
    return None


def _rule_based_rewrite(query: str, history: List[BaseMessage]) -> str:
    """
    Substitute pronouns with the last mentioned entity from history.
    Zero LLM latency — completes in microseconds.
    """
    entity = _extract_last_entity(history)
    if not entity:
        return query

    rewritten = query
    substitutions = [
        (r"\bhis\b", f"{entity}'s"),
        (r"\bher\b", f"{entity}'s"),
        (r"\btheir\b", f"{entity}'s"),
        (r"\bhe\b", entity),
        (r"\bshe\b", entity),
        (r"\bthey\b", entity),
        (r"\bthem\b", entity),
        (r"\bhim\b", entity),
        (r"\bthis person\b", entity),
        (r"\bthat person\b", entity),
        (r"\bthe same person\b", entity),
        (r"\bsame person\b", entity),
    ]
    for pattern, replacement in substitutions:
        new_text = re.sub(pattern, replacement, rewritten, flags=re.IGNORECASE)
        if new_text != rewritten:
            rewritten = new_text

    if rewritten.strip().lower() != query.strip().lower():
        logger.debug("Rule-based rewrite: %r → %r", query[:60], rewritten[:60])
    return rewritten


def rewrite_query(
    query: str,
    history: List[BaseMessage],
    llm=None,
) -> str:
    """
    Rewrite `query` into a standalone question using `history` as context.

    Uses rule-based pronoun substitution only (no LLM call).
    The `llm` parameter is retained for API compatibility but unused.
    """
    if not history or not _needs_rewriting(query):
        logger.debug("Query rewriting skipped for: %r", query[:60])
        return query

    return _rule_based_rewrite(query, history)
