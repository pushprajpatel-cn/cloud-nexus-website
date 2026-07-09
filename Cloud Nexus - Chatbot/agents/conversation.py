"""Detect and classify casual conversation so it bypasses the RAG pipeline."""

from __future__ import annotations

import re
from typing import Any

# ---------------------------------------------------------------------------
# Pattern groups — anchored (^) for short chat-style messages; also allow
# a trailing "?" or "!" and optional polite filler ("there", "everyone").
# ---------------------------------------------------------------------------
_PUNCT = r"[\s!.,?]*$"
_OPTIONAL_THERE = r"(?:\s+there|\s+everyone)?"

_GREETING = re.compile(
    rf"^\s*(?:"
    rf"hi|hello|hey|hiya|yo|howdy|greetings|"
    rf"good\s*(?:morning|afternoon|evening|night)"
    rf"){_OPTIONAL_THERE}{_PUNCT}",
    re.IGNORECASE,
)

_THANKS = re.compile(
    r"^\s*(?:thanks|thank\s*you|thx|ty|much\s+appreciated|appreciate\s+it)"
    + _PUNCT,
    re.IGNORECASE,
)

_FAREWELL = re.compile(
    r"^\s*(?:"
    r"bye|goodbye|good\s*bye|see\s*(?:you|ya)(?:\s+later|\s+soon)?|"
    r"take\s+care|catch\s+you\s+later|talk\s+to\s+you\s+later|"
    r"have\s+a\s+(?:good|great|nice)\s+(?:day|evening|night|weekend)"
    r")" + _PUNCT,
    re.IGNORECASE,
)

_APOLOGY = re.compile(
    r"^\s*(?:"
    r"sorry|my\s+bad|apologies|pardon|excuse\s+me|"
    r"i(?:'m|\s+am)\s+sorry|forgive\s+me"
    r")" + _PUNCT,
    re.IGNORECASE,
)

_COMPLIMENT = re.compile(
    r"^\s*(?:"
    r"(?:great|good|nice|awesome|amazing|excellent|wonderful|fantastic)\s+job|"
    r"well\s+done|you(?:'re|\s+are)\s+(?:great|awesome|amazing|helpful|the\s+best)|"
    r"nice\s+(?:work|one)|love\s+(?:it|that)|that(?:'s|\s+is)\s+(?:great|awesome|helpful)"
    r")" + _PUNCT,
    re.IGNORECASE,
)

_ACK = re.compile(
    r"^\s*(?:ok|okay|k|cool|got\s+it|sounds\s+good|alright|sure|perfect|understood)"
    + _PUNCT,
    re.IGNORECASE,
)

_IDENTITY = re.compile(
    r"^\s*(?:"
    r"who\s+are\s+you|what\s+are\s+you|what(?:'s|\s+is)\s+your\s+name|"
    r"what\s+can\s+you\s+(?:do|help\s+(?:me\s+)?with)|"
    r"how\s+(?:can|do)\s+you\s+help(?:\s+me)?|"
    r"tell\s+me\s+about\s+yourself|introduce\s+yourself|"
    r"what\s+(?:do\s+you|are\s+you\s+able\s+to)\s+do"
    r")\b",
    re.IGNORECASE,
)

_WELLBEING = re.compile(
    r"^\s*(?:"
    r"how\s+are\s+you(?:\s+doing)?|how(?:'s|\s+is)\s+it\s+going|"
    r"how\s+have\s+you\s+been|how\s+do\s+you\s+do|"
    r"what(?:'s|\s+is)\s+up|whats\s+up|sup|"
    r"how\s+are\s+things|everything\s+ok(?:ay)?|you\s+alright"
    r")\b",
    re.IGNORECASE,
)

# Longer casual openers that still aren't knowledge requests.
_CASUAL_OPENER = re.compile(
    r"^\s*(?:"
    r"(?:hi|hello|hey)[,!.\s]+(?:how\s+are\s+you|good\s+(?:morning|afternoon|evening))|"
    r"good\s+(?:morning|afternoon|evening)[,!.\s]+(?:how\s+are\s+you)?|"
    r"nice\s+to\s+(?:meet|see)\s+you"
    r")\b",
    re.IGNORECASE,
)

_CATEGORY_ORDER: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("greeting", _GREETING),
    ("thanks", _THANKS),
    ("farewell", _FAREWELL),
    ("apology", _APOLOGY),
    ("compliment", _COMPLIMENT),
    ("acknowledgment", _ACK),
    ("identity", _IDENTITY),
    ("wellbeing", _WELLBEING),
    ("casual_opener", _CASUAL_OPENER),
)

# Canned replies for exact short phrases — warm but concise (WhatsApp-style).
_INSTANT_REPLIES: dict[str, str] = {
    "greeting": (
        "Hey! I'm the Cloud Nexus Assistant. "
        "Ask me about our team, policies, services, or anything company-related."
    ),
    "thanks": "You're welcome! Happy to help with anything Cloud Nexus-related.",
    "farewell": "Take care! Come back anytime you need company info.",
    "apology": "No worries at all! How can I help you with Cloud Nexus today?",
    "compliment": "Thanks, that's kind of you! What can I look up for you?",
    "acknowledgment": "Sounds good! Let me know if you need anything else.",
    "identity": (
        "I'm the Cloud Nexus Assistant — I help with company info like team members, "
        "HR policies, services, and internal processes."
    ),
}

# Categories that benefit from a short LLM reply (tone varies with phrasing).
_LLM_CONVERSATION_CATEGORIES = frozenset({"wellbeing", "casual_opener"})


def classify_conversation(query: str) -> str | None:
    """Return a conversation category, or None if this looks like a knowledge query."""
    q = query.strip()
    if not q or len(q) > 200:
        return None
    for category, pattern in _CATEGORY_ORDER:
        if pattern.search(q):
            return category
    return None


def is_conversational(query: str) -> bool:
    """True when the message is casual chat rather than a company/knowledge question."""
    return classify_conversation(query) is not None


def needs_llm_conversation(query: str) -> bool:
    """True when we should answer conversationally via the LLM (not a canned line)."""
    category = classify_conversation(query)
    return category is not None and category in _LLM_CONVERSATION_CATEGORIES


def try_instant_conversation(query: str) -> dict[str, Any] | None:
    """
    Return a fully-formed response for common exact phrases.
    Returns None when the LLM should generate a tailored conversational reply.
    """
    category = classify_conversation(query)
    if category is None or category in _LLM_CONVERSATION_CATEGORIES:
        return None

    reply = _INSTANT_REPLIES.get(category)
    if reply is None:
        return None

    return {
        "final_response": reply,
        "query_type": "conversation",
        "retrieved_docs": [],
        "follow_up": None,
        "source_labels": [],
        "instant": True,
    }
