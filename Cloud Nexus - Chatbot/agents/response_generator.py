from __future__ import annotations

import logging
import re
from typing import Any, Dict, Iterator, List, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config.settings import get_llm
from agents.conversation import classify_conversation, is_conversational
from agents.router import QueryType
from agents.state import AgentState
from agents.instant_responses import try_instant_response


logger = logging.getLogger(__name__)

# How many prior turns to carry forward so replies feel continuous rather
# than like isolated, one-shot answers.
HISTORY_WINDOW = 2

# Hard ceiling on characters sent to the model as retrieved context.
_MAX_CONTEXT_CHARS = 4_000
_MAX_CONTEXT_CHARS_SIMPLE = 2_500
_MAX_DOC_CHARS = 1_200

# Companion budget for conversation history.
_MAX_HISTORY_CHARS = 1_500

_LOG_PREVIEW_CHARS = 120

try:
    from groq import APIConnectionError, APIStatusError, RateLimitError

    _RETRYABLE_ERRORS: tuple[type[Exception], ...] = (
        APIConnectionError,
        APIStatusError,
        RateLimitError,
        TimeoutError,
        ConnectionError,
    )
except ImportError:  # pragma: no cover - defensive fallback
    _RETRYABLE_ERRORS = (TimeoutError, ConnectionError)


# --------------------------------------------------------------------------- #
# Lightweight social/meta detection (delegates to agents.conversation)
# --------------------------------------------------------------------------- #

def _is_social(text: str) -> bool:
    return is_conversational(text)


# --------------------------------------------------------------------------- #
# Context formatting
# --------------------------------------------------------------------------- #

def _normalize_for_dedup(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def format_retrieved_context(docs: List[Any], query: str = "") -> str:
    """Formats retrieved LangChain documents into structured text for the prompt.

    Deduplicates near-identical chunks (common with overlapping splits over
    the same record) and stops adding sources once the character budget is
    hit, rather than truncating mid-document.
    """
    if not docs:
        return "NO_MATCHING_RECORDS_FOUND"

    context_budget = _context_char_budget(query, docs)

    formatted_parts: List[str] = []
    running_length = 0
    seen_content: set[str] = set()
    skipped_duplicates = 0
    source_index = 0

    for doc in docs:
        content = (doc.page_content or "").strip()
        if not content:
            continue

        # Truncate individual doc content so multiple sources always fit
        if len(content) > _MAX_DOC_CHARS:
            content = content[:_MAX_DOC_CHARS] + "..."

        dedup_key = _normalize_for_dedup(content)
        if dedup_key in seen_content:
            skipped_duplicates += 1
            continue
        seen_content.add(dedup_key)

        meta = getattr(doc, "metadata", None) or {}
        source_type = meta.get("source_type", "unknown")
        source_index += 1

        part = (
            f"[Source {source_index}]\n"
            f"Type: {str(source_type).upper()}\n"
            f"File: {meta.get('source_file', 'N/A')}\n"
        )
        if "page" in meta:
            part += f"Page: {meta.get('page')}\n"
        if "score" in meta:
            try:
                part += f"Relevance: {float(meta['score']):.2f}\n"
            except (TypeError, ValueError):
                pass
        part += f"Content:\n{content}"

        if running_length + len(part) > context_budget and formatted_parts:
            logger.debug(
                "Context budget (%d chars) reached; kept %d source(s).",
                context_budget,
                len(formatted_parts),
            )
            break

        formatted_parts.append(part)
        running_length += len(part)

    if skipped_duplicates:
        logger.info("Skipped %d duplicate/near-duplicate retrieved chunk(s).", skipped_duplicates)

    if not formatted_parts:
        return "NO_MATCHING_RECORDS_FOUND"

    return "\n\n".join(formatted_parts)


# --------------------------------------------------------------------------- #
# Dynamic length instruction
# --------------------------------------------------------------------------- #

def _get_length_instruction(query: str, retrieved_docs: list) -> str:
    """Return length/style instruction based on query complexity."""
    if _wants_detail(query):
        return (
            "The user wants detail: up to 250 words max. Still use short WhatsApp-style "
            "paragraphs (1-3 lines each, blank line between). No headings."
        )

    query_lower = query.lower()
    comparison_signals = [
        "compare", "difference", "vs", "versus", "list all", "what are all", "summarize",
    ]
    if any(sig in query_lower for sig in comparison_signals) or len(retrieved_docs) >= 4:
        return (
            "Aim for 100-150 words. Use 3-4 short paragraphs. Cover the key facts without filler."
        )

    single_fact_signals = [
        "who is", "when did", "where is", "what is the phone",
        "what is the email", "date of joining", "contact",
    ]
    if any(sig in query_lower for sig in single_fact_signals):
        return "Aim for 50-80 words. One or two short paragraphs. Lead with the direct answer."

    return "Aim for 50-120 words. Two or three short paragraphs. Answer directly in the first sentence."


def _wants_detail(query: str) -> bool:
    detail_signals = [
        "in detail", "explain more", "tell me more", "elaborate",
        "full details", "comprehensive", "more about", "deep dive",
    ]
    return any(sig in query.lower() for sig in detail_signals)


def _context_char_budget(query: str, retrieved_docs: list) -> int:
    query_lower = query.lower()
    single_fact_signals = ["who is", "when did", "where is", "what is the phone",
                           "what is the email", "date of joining", "contact"]
    if any(sig in query_lower for sig in single_fact_signals) and len(retrieved_docs) <= 3:
        return _MAX_CONTEXT_CHARS_SIMPLE
    return _MAX_CONTEXT_CHARS


def _max_tokens_for_query(query: str, retrieved_docs: list, query_type: str) -> int:
    if query_type == QueryType.OUT_OF_SCOPE.value:
        if is_conversational(query):
            return 120
        return 80
    if _wants_detail(query):
        return 280
    query_lower = query.lower()
    single_fact_signals = [
        "who is", "when did", "where is", "what is the phone",
        "what is the email", "date of joining", "contact",
    ]
    if any(sig in query_lower for sig in single_fact_signals):
        return 100
    comparison_signals = ["compare", "difference", "vs", "versus", "list all", "summarize"]
    if any(sig in query_lower for sig in comparison_signals) or len(retrieved_docs) >= 4:
        return 200
    return 150


# --------------------------------------------------------------------------- #
# Source attribution
# --------------------------------------------------------------------------- #

def _source_label(doc) -> str:
    meta = doc.metadata if hasattr(doc, "metadata") else {}
    source_type = meta.get("source_type", "")
    source_file = meta.get("source_file", "")

    if source_type == "employee":
        return f"Team Directory ({meta.get('name', 'employee')})"
    if source_type == "team_roster":
        return f"Team Directory ({meta.get('team', 'roster')})"
    if source_type == "knowledge_base":
        return f"Knowledge Base ({meta.get('category', 'Q&A')})"
    if source_type == "company_document":
        return (
            source_file
            .replace("cloudnexus_", "")
            .replace(".json", "")
            .replace("_", " ")
            .title()
        )
    if source_type == "pdf":
        return f"PDF Document ({source_file})"
    return source_file or "Internal document"


def format_source_labels(retrieved_docs: list) -> list[str]:
    """Return deduplicated human-readable source labels used in the answer."""
    seen: set[str] = set()
    labels: list[str] = []
    for doc in retrieved_docs:
        label = _source_label(doc)
        if label not in seen:
            seen.add(label)
            labels.append(label)
    return labels


def _format_sources(retrieved_docs: list) -> str:
    """Legacy string format for backward compatibility."""
    labels = format_source_labels(retrieved_docs)
    if not labels:
        return ""
    return "Sources: " + " · ".join(labels)


# --------------------------------------------------------------------------- #
# System prompts
# --------------------------------------------------------------------------- #

COMPANY_KNOWLEDGE_PROMPT = """\
You are the Cloud Nexus Assistant — a friendly, professional colleague chatting on WhatsApp.

Retrieved records:
---
{context}
---

Write the answer using ONLY the retrieved records:
- {length_instruction}
- Lead with the direct answer in the first sentence.
- Use short paragraphs (1-3 lines each). Put a blank line between paragraphs.
- Sound natural and conversational, not like a report.
- Use **bold** for key names, roles, dates, or numbers (markdown bold only).
- Use bullet points only when listing 3 or more distinct items.
- No headings. Never cite "Source 1" or similar labels in the reply.
- If NO_MATCHING_RECORDS_FOUND, say so briefly. Never guess.
- If one helpful follow-up question would genuinely help the user, add it as the very last line \
exactly like: Follow-up: <your question>
- Otherwise do NOT add a follow-up line.
"""

OUT_OF_SCOPE_PROMPT = """\
You are the Cloud Nexus Assistant on WhatsApp.

The user's message is out of scope (not about Cloud Nexus).

Reply in 1-2 short, friendly sentences. Politely decline and mention you help with company topics \
(people, policies, services, tech stack). No follow-up line.
"""

SOCIAL_PROMPT = """\
You are the Cloud Nexus Assistant — a friendly, professional colleague chatting on WhatsApp.

The user sent casual conversation (greeting, thanks, farewell, small talk, "how are you", \
who you are, etc.) — NOT a company knowledge question.

Reply in 1-2 short, warm, natural sentences:
- Match their tone (greet back, thank them, wish them well, etc.).
- For "how are you" / wellbeing: say you're doing well and offer to help with Cloud Nexus topics.
- For "who are you" / capabilities: briefly say you're the Cloud Nexus assistant and what you help with.
- Do NOT refuse or say you can only answer company questions unless they asked something off-topic.
- Keep it concise — like a real chat message, not a paragraph.
- No follow-up line.
"""

_CONVERSATION_HINTS = {
    "wellbeing": "They asked how you are or what's up — respond warmly and pivot gently to helping them.",
    "casual_opener": "They opened with a friendly greeting combo — greet back naturally.",
    "greeting": "They said hello — greet back warmly.",
    "thanks": "They thanked you — acknowledge graciously.",
    "farewell": "They're saying goodbye — wish them well.",
    "apology": "They apologized — reassure them it's fine.",
    "compliment": "They gave a compliment — thank them briefly.",
    "acknowledgment": "They acknowledged your last message — keep it brief and open.",
    "identity": "They asked who you are or what you can do — introduce yourself briefly.",
}

_FALLBACK_OUT_OF_SCOPE_MESSAGE = (
    "I'm sorry, I'm a company-specific assistant and can only answer questions related to Cloud Nexus."
)
_FALLBACK_SOCIAL_MESSAGE = (
    "Hey! I'm doing well, thanks for asking. I'm the Cloud Nexus Assistant — "
    "happy to help with team info, policies, or anything company-related."
)
_FALLBACK_RAG_ERROR_MESSAGE = (
    "Something went wrong while I was putting that answer together. "
    "Please try asking again, and if it keeps happening, let IT support know."
)


def _log_preview(text: str) -> str:
    return text if len(text) <= _LOG_PREVIEW_CHARS else text[:_LOG_PREVIEW_CHARS] + "..."


_SOURCE_REF_RE = re.compile(
    r"(\[Source\s*\d+\]|\(Source\s*\d+\)|Source\s*\d+:?)",
    re.IGNORECASE,
)


_FOLLOWUP_RE = re.compile(r"\n\s*Follow-up:\s*(.+)\s*$", re.IGNORECASE | re.DOTALL)


def _parse_follow_up(text: str) -> tuple[str, str | None]:
    """Split optional follow-up suggestion from the main response body."""
    match = _FOLLOWUP_RE.search(text)
    if not match:
        return text.strip(), None
    body = text[: match.start()].strip()
    follow_up = match.group(1).strip()
    if follow_up and not follow_up.endswith("?"):
        follow_up = follow_up.rstrip(".") + "?"
    return body, follow_up or None


def postprocess_response(text: str, retrieved_docs: list | None = None) -> dict[str, Any]:
    """Normalize response text and extract follow-up + source metadata for the API."""
    cleaned = _strip_source_refs(text)
    body, follow_up = _parse_follow_up(cleaned)
    labels = format_source_labels(retrieved_docs or [])
    return {
        "response": body,
        "follow_up": follow_up,
        "source_labels": labels,
        "sources": _format_sources(retrieved_docs or []) if labels else "",
    }


def _strip_source_refs(text: str) -> str:
    """Remove any accidental [Source N] / (Source N) labels from LLM output."""
    return _SOURCE_REF_RE.sub("", text).strip()


def _finalize_response(state: AgentState, raw_text: str) -> dict[str, Any]:
    """Apply post-processing and attach presentation metadata to state."""
    retrieved_docs = state.get("retrieved_docs", [])
    parsed = postprocess_response(raw_text, retrieved_docs)
    state["final_response"] = parsed["response"]
    state["follow_up"] = parsed["follow_up"]
    state["source_labels"] = parsed["source_labels"]
    return parsed


def _last_user_text(messages: List[Any]) -> Optional[str]:
    if not messages:
        return None
    content = messages[-1].content
    if not isinstance(content, str) or not content.strip():
        return None
    return content.strip()


def _recent_history(messages: List[BaseMessage], exclude_last: bool = False) -> List[BaseMessage]:
    """Returns the last HISTORY_WINDOW turns, further trimmed to fit
    _MAX_HISTORY_CHARS so a few oversized turns can't crowd out the
    system prompt / retrieved context / room for the answer."""
    history = messages[:-1] if exclude_last else messages
    windowed = history[-HISTORY_WINDOW:]

    bounded: List[BaseMessage] = []
    running_length = 0
    # Walk backwards so we keep the most recent turns if we have to drop any.
    for msg in reversed(windowed):
        content_len = len(msg.content) if isinstance(msg.content, str) else 0
        if bounded and running_length + content_len > _MAX_HISTORY_CHARS:
            break
        bounded.append(msg)
        running_length += content_len

    bounded.reverse()
    return bounded


# --------------------------------------------------------------------------- #
# Response builders
# --------------------------------------------------------------------------- #

@retry(
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    wait=wait_exponential(multiplier=0.2, min=0.2, max=4),
    stop=stop_after_attempt(2),
    reraise=True,
)
def _invoke_llm(messages: List[BaseMessage], temperature: float, max_tokens: int = 200):
    llm = get_llm(temperature=temperature, max_tokens=max_tokens)
    return llm.invoke(messages)


def _stream_llm(messages: List[BaseMessage], temperature: float, max_tokens: int = 200) -> Iterator[str]:
    llm = get_llm(temperature=temperature, max_tokens=max_tokens)
    for chunk in llm.stream(messages):
        content = chunk.content
        if isinstance(content, str) and content:
            yield content


def _social_system_prompt(user_query: str) -> str:
    category = classify_conversation(user_query)
    hint = _CONVERSATION_HINTS.get(category or "", "")
    if hint:
        return f"{SOCIAL_PROMPT}\nContext: {hint}"
    return SOCIAL_PROMPT


def _build_response_prompt(
    state: AgentState,
) -> tuple[List[BaseMessage], float, str, int] | tuple[None, None, str, int]:
    """
    Build prompt messages for response generation.

    Returns (messages, temperature, fallback_text). When messages is None,
    the caller should use fallback_text directly without calling the LLM.
    """
    query_type = state.get("query_type", QueryType.OUT_OF_SCOPE.value)
    retrieved_docs = state.get("retrieved_docs", [])
    messages = state.get("messages", [])

    if not messages:
        return None, None, "I didn't receive any question.", 0

    last_user_query = _last_user_text(messages)
    if last_user_query is None:
        return None, None, "I couldn't read that message - could you rephrase it as text?", 0

    max_tokens = _max_tokens_for_query(last_user_query, retrieved_docs, query_type)

    if query_type == QueryType.OUT_OF_SCOPE.value:
        if _is_social(last_user_query):
            prompt_messages: List[BaseMessage] = [
                SystemMessage(content=_social_system_prompt(last_user_query))
            ]
            prompt_messages.extend(_recent_history(messages))
            prompt_messages.append(HumanMessage(content=last_user_query))
            return prompt_messages, 0.5, _FALLBACK_SOCIAL_MESSAGE, max_tokens

        prompt_messages = [SystemMessage(content=OUT_OF_SCOPE_PROMPT)]
        prompt_messages.extend(_recent_history(messages))
        prompt_messages.append(HumanMessage(content=last_user_query))
        return prompt_messages, 0.4, _FALLBACK_OUT_OF_SCOPE_MESSAGE, max_tokens

    context_str = format_retrieved_context(retrieved_docs, last_user_query)
    length_instruction = _get_length_instruction(last_user_query, retrieved_docs)
    system_content = COMPANY_KNOWLEDGE_PROMPT.format(
        context=context_str,
        length_instruction=length_instruction,
    )
    history = _recent_history(messages, exclude_last=True)
    prompt_messages = [SystemMessage(content=system_content)]
    prompt_messages.extend(history)
    prompt_messages.append(HumanMessage(content=last_user_query))
    return prompt_messages, 0.2, _FALLBACK_RAG_ERROR_MESSAGE, max_tokens


def stream_response_tokens(state: AgentState) -> Iterator[str]:
    """Stream LLM tokens for a prepared state and set final_response when done."""
    prompt_messages, temperature, fallback, max_tokens = _build_response_prompt(state)
    if prompt_messages is None:
        state["final_response"] = fallback
        yield fallback
        return

    tokens: List[str] = []
    try:
        for token in _stream_llm(prompt_messages, temperature, max_tokens):
            tokens.append(token)
            yield token
        _finalize_response(state, "".join(tokens))
    except Exception:
        logger.exception("Error in streaming response generation.")
        state["final_response"] = fallback
        state["follow_up"] = None
        state["source_labels"] = []
        yield fallback
        return


def _generate_simple_response(system_prompt: str, messages: List[BaseMessage], fallback: str) -> str:
    """Shared path for social and out-of-scope replies."""
    prompt_messages: List[BaseMessage] = [SystemMessage(content=system_prompt)]
    prompt_messages.extend(_recent_history(messages, exclude_last=True))
    last_query = _last_user_text(messages) or ""
    if last_query:
        prompt_messages.append(HumanMessage(content=last_query))

    try:
        response = _invoke_llm(
            prompt_messages,
            temperature=0.5,
            max_tokens=_max_tokens_for_query(last_query, [], QueryType.OUT_OF_SCOPE.value),
        )
        return response.content
    except Exception:
        logger.exception("Error generating response after retries.")
        return fallback


def _generate_rag_response(system_prompt: str, context_str: str, messages: List[BaseMessage], user_query: str, retrieved_docs: list) -> str:
    """
    Build the RAG prompt as real message objects (not template tuples) so
    history/content containing literal `{}` can never be misparsed as
    template variables - see module docstring for why this matters.
    """
    length_instruction = _get_length_instruction(user_query, retrieved_docs)
    system_content = system_prompt.format(context=context_str, length_instruction=length_instruction)
    history = _recent_history(messages, exclude_last=True)

    prompt_messages: List[BaseMessage] = [SystemMessage(content=system_content)]
    prompt_messages.extend(history)
    prompt_messages.append(HumanMessage(content=user_query))

    response = _invoke_llm(
        prompt_messages,
        temperature=0.2,
        max_tokens=_max_tokens_for_query(user_query, retrieved_docs, QueryType.COMPANY_QUERY.value),
    )
    return response.content


# --------------------------------------------------------------------------- #
# Node entry point
# --------------------------------------------------------------------------- #

def response_generator_node(state: AgentState) -> Dict[str, Any]:
    """
    Response Generator Agent.

    Produces a natural, well-formatted answer grounded in retrieved context
    (for company_query), a warm brief reply (for greetings/meta questions),
    or a polite decline (for genuine out_of_scope questions).
    """
    query_type = state.get("query_type", QueryType.OUT_OF_SCOPE.value)
    retrieved_docs = state.get("retrieved_docs", [])
    messages = state.get("messages", [])

    if not messages:
        return {"final_response": "I didn't receive any question.", "messages": []}

    last_user_query = _last_user_text(messages)
    if last_user_query is None:
        final_ans = "I couldn't read that message - could you rephrase it as text?"
        return {"final_response": final_ans, "messages": [AIMessage(content=final_ans)]}

    logger.info(
        "Generating response for query type: '%s' | query preview: '%s'",
        query_type,
        _log_preview(last_user_query),
    )

    if query_type == QueryType.OUT_OF_SCOPE.value:
        instant = try_instant_response(last_user_query, query_type)
        if instant is not None:
            return {
                "final_response": instant["final_response"],
                "follow_up": None,
                "source_labels": [],
                "messages": [AIMessage(content=instant["final_response"])],
            }

        if _is_social(last_user_query):
            raw = _generate_simple_response(
                _social_system_prompt(last_user_query),
                messages,
                _FALLBACK_SOCIAL_MESSAGE,
            )
        else:
            raw = _generate_simple_response(OUT_OF_SCOPE_PROMPT, messages, _FALLBACK_OUT_OF_SCOPE_MESSAGE)
        parsed = postprocess_response(raw, [])
        return {
            "final_response": parsed["response"],
            "follow_up": None,
            "source_labels": [],
            "messages": [AIMessage(content=parsed["response"])],
        }

    # Company Knowledge RAG response
    context_str = format_retrieved_context(retrieved_docs, last_user_query)

    try:
        raw = _generate_rag_response(
            COMPANY_KNOWLEDGE_PROMPT, context_str, messages, last_user_query, retrieved_docs
        )
        parsed = postprocess_response(raw, retrieved_docs)
        final_ans = parsed["response"]
    except Exception:
        logger.exception("Error in RAG response generation after retries.")
        final_ans = _FALLBACK_RAG_ERROR_MESSAGE
        parsed = {"follow_up": None, "source_labels": format_source_labels(retrieved_docs)}

    return {
        "final_response": final_ans,
        "follow_up": parsed.get("follow_up"),
        "source_labels": parsed.get("source_labels", []),
        "messages": [AIMessage(content=final_ans)],
    }