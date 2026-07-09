"""
agents/query_rewriter.py

Rewrites a follow-up question into a self-contained query using
recent conversation history.

Only fires when the query appears to reference a prior turn
(contains pronouns or implicit references). Direct questions skip rewriting.

The rewrite uses a single fast Groq LLM call at temperature 0.0.
To minimise latency, this runs in parallel with the KB lookup if possible
(see graph.py integration notes below).

Examples:
  History: "Who is Yash Singh?"  →  Bot answered about CTO
  Follow-up: "What are his skills?"
  Rewritten: "What are Yash Singh's key skills?"

  History: (empty)
  Follow-up: "What is the leave policy?"
  Rewritten: (unchanged — no pronoun/reference detected)
"""

from __future__ import annotations

import re
import logging
from typing import List

from langchain_core.messages import BaseMessage
from langchain_groq import ChatGroq

logger = logging.getLogger(__name__)

# Patterns that suggest a follow-up requiring rewriting
_PRONOUN_PATTERN = re.compile(
    r"\b(he|she|they|his|her|their|it|its|this person|that person|"
    r"the same|same person|them|him|who else|what else|also|too)\b",
    re.IGNORECASE,
)


def _needs_rewriting(query: str) -> bool:
    """Return True if the query contains pronouns or implicit references."""
    return bool(_PRONOUN_PATTERN.search(query))


def _format_history(messages: List[BaseMessage], max_turns: int = 3) -> str:
    """Format the last max_turns of conversation as a plain-text string."""
    recent = messages[-(max_turns * 2):]  # 2 messages per turn
    lines = []
    for msg in recent:
        role = "User" if msg.type == "human" else "Assistant"
        lines.append(f"{role}: {msg.content}")
    return "\n".join(lines)


def rewrite_query(
    query: str,
    history: List[BaseMessage],
    llm: ChatGroq,
) -> str:
    """
    Rewrite `query` into a standalone question using `history` as context.

    Parameters
    ----------
    query   : the user's latest message
    history : list of LangChain message objects (HumanMessage / AIMessage)
    llm     : an initialised ChatGroq instance (reuse the one from router.py)

    Returns
    -------
    str — rewritten query, or the original query if rewriting is skipped
          or fails.
    """
    if not history or not _needs_rewriting(query):
        logger.debug("Query rewriting skipped for: %r", query[:60])
        return query

    formatted_history = _format_history(history)

    prompt = f"""Given the conversation history below and the follow-up question, \
rewrite the follow-up question to be a fully self-contained question that includes \
all referenced entities (names, roles, topics). Do not answer the question. \
Output only the rewritten question, nothing else.

Conversation history:
{formatted_history}

Follow-up question: {query}

Standalone question:"""

    try:
        response = llm.invoke(prompt)
        rewritten = response.content.strip()
        if rewritten and len(rewritten) < 300:  # sanity check
            logger.debug("Query rewritten: %r → %r", query[:60], rewritten[:60])
            return rewritten
    except Exception:
        logger.exception("Query rewriting failed; using original query.")

    return query
