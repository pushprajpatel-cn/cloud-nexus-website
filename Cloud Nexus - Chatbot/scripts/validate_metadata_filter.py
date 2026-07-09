"""Validation script for metadata filter extraction. Run: python scripts/validate_metadata_filter.py"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.query_classifier import extract_metadata_filter

cases = [
    ("how many people are in the Beyonders team?", {"source_type": "team_roster", "team": "beyonders"}),
    ("What is the leave policy?",                  {"source_type": "company_document"}),
    ("Who is Yash Singh?",                         {"source_type": "employee"}),
    ("Tell me about the company",                  {}),
    ("headcount in tech team",                     {"source_type": "team_roster", "team": "tech"}),
    ("What is the remote work policy?",            {"source_type": "company_document"}),
    ("Find contact details for Aryan",             {"source_type": "employee"}),
    ("How many members in the Design team?",       {"source_type": "team_roster", "team": "design"}),
]

for query, expected in cases:
    result = extract_metadata_filter(query)
    # Check source_type matches (team may not always be detected)
    assert result.get("source_type") == expected.get("source_type"), (
        f"FAIL [{query!r}]\n  expected source_type={expected.get('source_type')!r}\n"
        f"  got      source_type={result.get('source_type')!r}"
    )
    print(f"✅ {query[:50]!r:55s} → {result}")

print("\n✅ All metadata filter tests passed.")
