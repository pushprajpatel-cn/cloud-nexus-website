"""
data_loaders/json_loader.py

Loads structured company JSON (employee/team directory, and other company
JSON docs) into LangChain Documents for indexing.

Root cause this rewrite fixes
------------------------------
Company-level queries (policies, services, tech stack) were answering well
because those JSON files are shallow - a handful of top-level sections that
survive naive JSON-to-text flattening intact.

Person queries were not, because `cloud_nexus_team_directory.json` is a
*dict of arrays of person objects* (team_name -> [ {name, job_title, ...},
... ]). Evidence from the running chatbot:

1. "How many members in Founders Office?" returned "Item 1...Item 5" -
   Founders Office has *exactly* 5 members, so retrieval genuinely pulled
   the whole team. But the answer had no names. That only happens if the
   text handed to the LLM enumerated the 5 records without preserving
   labeled fields per record (e.g. serializing the list positionally
   instead of walking each dict's keys) - a chunking/formatting bug, not a
   ranking or top-k bug.
2. Aryan Patel and Satyam Tiwari are listed in *two different* team arrays
   in the source file itself (confirmed by inspection), with slightly
   different location/contact in each copy. Without reconciliation, every
   retrieval surfaces both records as if they were unrelated facts, and the
   bot reports "two different teams" instead of flagging the conflict.
3. One Document per *team* (25 people in `beyonders_team`, in one chunk)
   means a query about a single person retrieves - and burns context
   budget on - 24 irrelevant records, and dilutes that person's own
   embedding signal inside a huge team-sized vector.

Fix: one Document per person (proper embedding signal, minimal irrelevant
content), each field explicitly labeled in natural language, one Document
per team as a *roster* (for "how many / who is on" aggregate queries, which
per-person chunking can never answer reliably), and duplicate full-name
records across team arrays merged into a single reconciled Document instead
of left to silently contradict each other.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

from langchain_core.documents import Document

logger = logging.getLogger(__name__)


def _humanize_team_key(key: str) -> str:
    return key.replace("_", " ").replace("team", "").strip().title() or key


def _clean(value: Any) -> str:
    """Renders a field value as plain text; returns '' for empty/None so
    blank fields are skipped instead of printed as 'None' or '[]'."""
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value if v)
    return str(value).strip()


def _is_team_directory_schema(data: Any) -> bool:
    """Detects the team_name -> [person, ...] shape specifically, so this
    loader doesn't misfire on other company JSON (policies, profile, etc.)
    that happen to also be top-level dicts."""
    if not isinstance(data, dict) or not data:
        return False
    for value in data.values():
        if not isinstance(value, list) or not value:
            return False
        if not all(isinstance(item, dict) and "name" in item for item in value):
            return False
    return True


def _person_text(team_display: str, record: Dict[str, Any]) -> str:
    """Builds one natural-language paragraph per person with every field
    explicitly labeled, so both embedding similarity AND the LLM reading
    the final context can reliably identify the name and every attribute -
    no positional/enumerated ('Item N') serialization."""
    lines = [
        f"Name: {_clean(record.get('name'))}",
        f"Team: {team_display}",
    ]
    field_labels = [
        ("job_title", "Job Title"),
        ("department", "Department"),
        ("location", "Location"),
        ("contact", "Contact"),
        ("date_of_joining", "Date of Joining"),
        ("date_of_birth", "Date of Birth"),
        ("time_zone", "Work Arrangement"),
        ("key_skills", "Key Skills"),
    ]
    for field, label in field_labels:
        val = _clean(record.get(field))
        if val:
            lines.append(f"{label}: {val}")

    intro = _clean(record.get("professional_introduction"))
    if intro:
        lines.append(f"About {record.get('name')}: {intro}")

    return "\n".join(lines)


def load_team_directory(filepath: str) -> List[Document]:
    """Loads a team-directory-shaped JSON file into per-person Documents
    plus one roster Document per team.

    Genuine duplicate full-name records across different team arrays (a
    source-data issue, not a code bug - confirmed present in the raw file)
    are merged into a single Document that states both affiliations and
    flags any conflicting fields, rather than left as two silently
    contradictory chunks.
    """
    path = Path(filepath)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not _is_team_directory_schema(data):
        raise ValueError(
            f"{filepath} does not match the team-directory schema "
            "(dict of team_name -> list of person objects with a 'name' field)."
        )

    # Group every record by normalized full name so duplicates across team
    # arrays are caught before Documents are built.
    by_name: Dict[str, List[tuple[str, Dict[str, Any]]]] = defaultdict(list)
    for team_key, members in data.items():
        for record in members:
            name_key = _clean(record.get("name")).lower()
            if name_key:
                by_name[name_key].append((team_key, record))

    documents: List[Document] = []

    for name_key, entries in by_name.items():
        display_name = entries[0][1].get("name", name_key)
        teams_display = [_humanize_team_key(t) for t, _ in entries]

        if len(entries) == 1:
            team_key, record = entries[0]
            team_display = _humanize_team_key(team_key)
            text = _person_text(team_display, record)
        else:
            # Same person recorded under multiple team arrays. Merge rather
            # than emit contradictory chunks - and surface any field-level
            # disagreement explicitly instead of silently picking one.
            logger.warning(
                "Duplicate person record for '%s' found across teams: %s. Merging.",
                display_name,
                teams_display,
            )
            parts = [
                f"Name: {display_name}",
                f"Note: This person's record appears under multiple team listings in the "
                f"source data: {', '.join(teams_display)}.",
            ]
            for team_key, record in entries:
                parts.append(f"\nRecord under '{_humanize_team_key(team_key)}':")
                parts.append(_person_text(_humanize_team_key(team_key), record))
            text = "\n".join(parts)

        documents.append(
            Document(
                page_content=text,
                metadata={
                    "source_type": "employee",
                    "source_file": path.name,
                    "name": display_name,
                    "name_lower": name_key,
                    "teams": teams_display,
                    "is_merged_duplicate": len(entries) > 1,
                },
            )
        )

    # One roster Document per team so aggregate queries ("how many people in
    # X", "who is on team Y") have a single complete, authoritative source
    # instead of depending on the LLM to count scattered per-person chunks.
    for team_key, members in data.items():
        team_display = _humanize_team_key(team_key)
        names = [_clean(m.get("name")) for m in members if _clean(m.get("name"))]
        roster_text = (
            f"Team Roster: {team_display}\n"
            f"Total members: {len(names)}\n"
            f"Members: {', '.join(names)}"
        )
        documents.append(
            Document(
                page_content=roster_text,
                metadata={
                    "source_type": "team_roster",
                    "source_file": path.name,
                    "team": team_display,
                    "member_count": len(names),
                },
            )
        )

    logger.info(
        "Loaded %d person document(s) and %d team roster document(s) from %s",
        len(by_name),
        len(data),
        path.name,
    )
    return documents


def load_employee_json(filepath: str) -> List[Document]:
    """Entry point used by the ingestion pipeline. Dispatches to the
    team-directory loader when the file matches that schema; otherwise
    falls back to a generic (but still label-preserving) loader so other
    company JSON files aren't broken by this change."""
    path = Path(filepath)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if _is_team_directory_schema(data):
        return load_team_directory(filepath)

    return _load_generic_json(filepath, data)


def load_knowledge_base_json(filepath: str) -> List[Document]:
    """Loads knowledge_base.json with Q&A pairs into Documents.
    
    Each Q&A entry becomes a Document with the question patterns and answer
    combined, so the RAG system can retrieve relevant answers based on
    semantic similarity to user queries.
    """
    path = Path(filepath)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    documents: List[Document] = []

    if isinstance(data, list):
        for entry in data:
            if not isinstance(entry, dict):
                continue
            
            questions = entry.get("questions", [])
            answer = entry.get("answer", "")
            category = entry.get("category", "General")
            
            if not questions or not answer:
                continue
            
            # Combine all question variations with the answer
            questions_text = "\n".join(f"- {q}" for q in questions)
            content = f"Category: {category}\n\nQuestions:\n{questions_text}\n\nAnswer:\n{answer}"
            
            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "source_type": "knowledge_base",
                        "source_file": path.name,
                        "category": category,
                        "question_count": len(questions),
                    },
                )
            )

    logger.info(
        "Loaded %d knowledge base Q&A entries from %s",
        len(documents),
        path.name,
    )
    return documents


def _load_generic_json(filepath: str, data: Any) -> List[Document]:
    """Fallback for company JSON that isn't the team-directory shape
    (company profile, HR policy/process docs, operations data). Keeps each
    top-level section as its own Document with the key as a heading, so
    content stays label-preserving rather than positionally enumerated."""
    path = Path(filepath)
    documents: List[Document] = []

    def _section_text(key: str, value: Any) -> str:
        heading = key.replace("_", " ").title()
        if isinstance(value, (dict, list)):
            body = json.dumps(value, indent=2, ensure_ascii=False)
        else:
            body = str(value)
        return f"{heading}:\n{body}"

    if isinstance(data, dict):
        for key, value in data.items():
            documents.append(
                Document(
                    page_content=_section_text(key, value),
                    metadata={"source_type": "company_document", "source_file": path.name, "section": key},
                )
            )
    else:
        documents.append(
            Document(
                page_content=json.dumps(data, indent=2, ensure_ascii=False),
                metadata={"source_type": "company_document", "source_file": path.name},
            )
        )

    return documents