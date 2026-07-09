# scripts/validate_sources.py
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.response_generator import _format_sources
from langchain_core.documents import Document

docs = [
    Document(page_content="...", metadata={
        "source_type": "employee", "name": "Yash Singh",
        "source_file": "cloud_nexus_team_directory.json"
    }),
    Document(page_content="...", metadata={
        "source_type": "company_document",
        "source_file": "cloudnexus_hr_policy.json"
    }),
    Document(page_content="...", metadata={
        "source_type": "team_roster", "team": "Founders Office",
        "source_file": "cloud_nexus_team_directory.json"
    }),
]

result = _format_sources(docs)
print(f"Sources string: {result!r}")
assert "Yash Singh" in result
assert "Hr Policy" in result or "hr_policy" in result.lower() or "Hr Policy" in result
assert result.startswith("Sources:")
print("✅ Source attribution validation passed.")
