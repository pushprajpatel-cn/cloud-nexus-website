"""Direct factual lookup from indexed documents — skips LLM for simple queries."""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Any

from langchain_core.documents import Document

logger = logging.getLogger(__name__)

_WHO_IS = re.compile(
    r"\b(?:who is|who's|tell me about|find|lookup|contact (?:for|of)|"
    r"email (?:for|of)|phone (?:for|of)|role of|skills of)\s+(.+?)[\?\.!]*$",
    re.IGNORECASE,
)
_NAME_IN_QUERY = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b")
_TEAM_COUNT = re.compile(
    r"\b(?:how many|count|headcount|team size|number of)\s+"
    r"(?:people|members|employees)?\s*(?:in|on|are (?:in|on))?\s*(?:the\s+)?(.+?)(?:\s+team)?[\?\.!]*$",
    re.IGNORECASE,
)
_TEAM_ROSTER = re.compile(
    r"\b(?:who is on|who are on|list (?:the )?members (?:of|in)|members of|people (?:in|on))\s+"
    r"(?:the\s+)?(.+?)(?:\s+team)?[\?\.!]*$",
    re.IGNORECASE,
)

_FIELD_PATTERNS = {
    "contact": re.compile(r"\bContact:\s*(.+)", re.IGNORECASE),
    "job_title": re.compile(r"\bJob Title:\s*(.+)", re.IGNORECASE),
    "department": re.compile(r"\bDepartment:\s*(.+)", re.IGNORECASE),
    "location": re.compile(r"\bLocation:\s*(.+)", re.IGNORECASE),
    "team": re.compile(r"\bTeam:\s*(.+)", re.IGNORECASE),
    "date_of_joining": re.compile(r"\bDate of Joining:\s*(.+)", re.IGNORECASE),
    "key_skills": re.compile(r"\bKey Skills:\s*(.+)", re.IGNORECASE),
}


def _extract_field(text: str, field: str) -> str | None:
    match = _FIELD_PATTERNS.get(field)
    if not match:
        return None
    m = match.search(text)
    return m.group(1).strip() if m else None


def _normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


@lru_cache(maxsize=1)
def _build_indexes() -> tuple[dict[str, Document], dict[str, Document]]:
    """Build name→employee and team→roster indexes from persisted documents."""
    from vector_store.database import load_all_documents

    employees: dict[str, Document] = {}
    rosters: dict[str, Document] = {}

    for doc in load_all_documents():
        meta = doc.metadata or {}
        st = meta.get("source_type", "")
        if st == "employee":
            key = meta.get("name_lower") or _normalize_name(meta.get("name", ""))
            if key:
                employees[key] = doc
        elif st == "team_roster":
            team = str(meta.get("team", "")).lower()
            if team:
                rosters[team] = doc

    logger.info("Direct lookup index: %d employees, %d rosters.", len(employees), len(rosters))
    return employees, rosters


def invalidate_direct_lookup_cache() -> None:
    _build_indexes.cache_clear()


def _match_employee(name_hint: str, employees: dict[str, Document]) -> Document | None:
    hint = _normalize_name(name_hint)
    if not hint or len(hint) < 3:
        return None

    if hint in employees:
        return employees[hint]

    # Partial match only for hints with 4+ chars to avoid "hi" → false positives
    if len(hint) >= 4:
        for key, doc in employees.items():
            if hint in key or key.startswith(hint):
                return doc

    # Try first+last from query
    parts = hint.split()
    if len(parts) >= 2:
        for key, doc in employees.items():
            if all(p in key for p in parts):
                return doc

    return None


def _format_employee_answer(doc: Document, query: str) -> str:
    text = doc.page_content or ""
    name = doc.metadata.get("name", "This person")
    q = query.lower()

    if any(w in q for w in ("contact", "phone", "email", "reach")):
        contact = _extract_field(text, "contact")
        if contact:
            return f"**{name}**'s contact number is **{contact}**."

    if "skill" in q:
        skills = _extract_field(text, "key_skills")
        if skills:
            return f"**{name}**'s key skills include: {skills}."

    if any(w in q for w in ("role", "job", "title", "position")):
        title = _extract_field(text, "job_title")
        team = _extract_field(text, "team")
        if title:
            parts = [f"**{name}** is the **{title}**"]
            if team:
                parts.append(f"on the **{team}** team")
            return " ".join(parts) + "."

    # Default: concise profile
    title = _extract_field(text, "job_title") or "team member"
    team = _extract_field(text, "team")
    location = _extract_field(text, "location")
    contact = _extract_field(text, "contact")

    lines = [f"**{name}** is the **{title}**"]
    if team:
        lines.append(f"Team: **{team}**")
    if location:
        lines.append(f"Location: **{location}**")
    if contact:
        lines.append(f"Contact: **{contact}**")
    return "\n\n".join(lines)


def _match_team(team_hint: str, rosters: dict[str, Document]) -> Document | None:
    hint = team_hint.strip().lower()
    if not hint:
        return None

    for team_key, doc in rosters.items():
        if hint in team_key or team_key in hint:
            return doc
    return None


def try_direct_lookup(query: str) -> dict[str, Any] | None:
    """
    Attempt a zero-LLM answer from structured document metadata.
    Returns response dict or None if lookup cannot answer confidently.
    """
    q = query.strip()
    if len(q) < 5:
        return None

    # Skip casual chit-chat that might contain capitalized words
    from agents.instant_responses import classify_instant
    if classify_instant(q) is not None:
        return None

    employees, rosters = _build_indexes()
    if not employees and not rosters:
        return None

    # Team count / roster queries
    for pattern in (_TEAM_COUNT, _TEAM_ROSTER):
        m = pattern.search(q)
        if m:
            team_hint = m.group(1).strip()
            roster_doc = _match_team(team_hint, rosters)
            if roster_doc:
                text = roster_doc.page_content or ""
                team_name = roster_doc.metadata.get("team", team_hint)
                count = roster_doc.metadata.get("member_count", "?")
                members_match = re.search(r"Members:\s*(.+)", text)
                members = members_match.group(1).strip() if members_match else ""
                if _TEAM_COUNT.search(q):
                    answer = f"The **{team_name}** team has **{count}** members."
                    if members:
                        answer += f"\n\nMembers: {members}"
                else:
                    answer = f"**{team_name}** team members ({count} total):\n\n{members}"
                return _lookup_result(answer, [roster_doc])

    # Person queries
    name_hint: str | None = None
    m = _WHO_IS.search(q)
    if m:
        name_hint = m.group(1).strip()
    else:
        # Bare name only when query is clearly a name lookup (no greeting words)
        if re.search(r"\b(hi|hello|hey|thanks|bye|ok)\b", q, re.IGNORECASE):
            return None
        names = _NAME_IN_QUERY.findall(q)
        stop = {"Cloud Nexus", "Human Resources", "Team Directory"}
        names = [n for n in names if n not in stop and len(n) >= 4]
        if len(names) == 1 and len(q.split()) <= 4:
            name_hint = names[0]

    if name_hint:
        doc = _match_employee(name_hint, employees)
        if doc:
            answer = _format_employee_answer(doc, q)
            return _lookup_result(answer, [doc])

    return None


def _lookup_result(answer: str, docs: list[Document]) -> dict[str, Any]:
    from agents.response_generator import format_source_labels

    return {
        "final_response": answer,
        "query_type": "company_query",
        "retrieved_docs": docs,
        "follow_up": None,
        "source_labels": format_source_labels(docs),
        "instant": True,
        "direct_lookup": True,
    }
