"""
agents/query_classifier.py

Extracts a metadata pre-filter dict from a user query using regex and
keyword rules. No LLM call. Returns a dict (possibly empty) that
vector_store/database.py can use to filter documents before scoring.

Filter keys match the metadata schema stored in FAISS (index.pkl):
  source_type : "employee" | "team_roster" | "company_document"
  team        : str  (team name, lowercase)

Rules (evaluated in order, first match wins):
  1. Roster/count queries   → source_type: team_roster
  2. Person-name queries    → source_type: employee
  3. Policy/HR queries      → source_type: company_document
  4. No match               → {} (no filter, full search)
"""

from __future__ import annotations

import re
from typing import Dict, Any

# Compiled once at import time
_ROSTER_PATTERNS = re.compile(
    r"\b(how many|team size|headcount|roster|member[s]? of|people (in|on))\b",
    re.IGNORECASE,
)

_PERSON_PATTERNS = re.compile(
    r"\b(who is|find|contact|email|phone|skills of|role of|joined|doj)\b",
    re.IGNORECASE,
)

_POLICY_PATTERNS = re.compile(
    r"\b(policy|leave|pto|benefit|onboard|notice|appraisal|process|procedure"
    r"|hr|handbook|remote|wfh|reimburs)\b",
    re.IGNORECASE,
)

# Known team names in your data — update this list if teams change
_KNOWN_TEAMS = [
    "founders office", "beyonders", "bda", "tech", "design",
    "marketing", "operations", "finance", "hr",
]


def extract_metadata_filter(query: str) -> Dict[str, Any]:
    """
    Analyse `query` and return a metadata filter dict.

    Parameters
    ----------
    query : raw user query string

    Returns
    -------
    dict  e.g. {"source_type": "team_roster"}
          or   {"source_type": "employee"}
          or   {}   (no filter)

    Examples
    --------
    >>> extract_metadata_filter("how many people are in the Beyonders team?")
    {'source_type': 'team_roster', 'team': 'beyonders'}

    >>> extract_metadata_filter("What is the leave policy?")
    {'source_type': 'company_document'}

    >>> extract_metadata_filter("Who is Yash Singh?")
    {'source_type': 'employee'}

    >>> extract_metadata_filter("Tell me about the company")
    {}
    """
    query_lower = query.lower()
    result: Dict[str, Any] = {}

    if _ROSTER_PATTERNS.search(query):
        result["source_type"] = "team_roster"
        # Try to detect which team
        for team in _KNOWN_TEAMS:
            if team in query_lower:
                result["team"] = team
                break
        return result

    if _PERSON_PATTERNS.search(query):
        result["source_type"] = "employee"
        return result

    if _POLICY_PATTERNS.search(query):
        result["source_type"] = "company_document"
        return result

    return {}
