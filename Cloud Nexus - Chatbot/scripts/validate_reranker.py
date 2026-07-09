"""Quick smoke test for the reranker. Run: python scripts/validate_reranker.py"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_core.documents import Document
from agents.reranker import Reranker

reranker = Reranker()

docs = [
    Document(page_content="Name: Yash Singh\nJob Title: CTO", metadata={"source_type": "employee"}),
    Document(page_content="Team Roster: Founders Office\nMembers: Yash, Kaustubh", metadata={"source_type": "team_roster"}),
    Document(page_content="Leave Policy: 18 days annual leave", metadata={"source_type": "company_document"}),
    Document(page_content="Name: Aryan Patel\nJob Title: BDA", metadata={"source_type": "employee"}),
    Document(page_content="Name: Kaustubh Singh\nJob Title: CEO", metadata={"source_type": "employee"}),
    Document(page_content="Tech Stack: AWS, Kubernetes, Python", metadata={"source_type": "company_document"}),
]

results = reranker.rerank("Who is the CTO?", docs, top_n=3)

assert len(results) == 3, f"Expected 3 results, got {len(results)}"
assert results[0].metadata.get("rerank_score") is not None, "rerank_score missing"
assert "CTO" in results[0].page_content, f"Top result should be CTO doc, got: {results[0].page_content[:60]}"

print("✅ Reranker validation passed.")
print(f"Top result: {results[0].page_content[:80]}")
print(f"Rerank score: {results[0].metadata['rerank_score']}")
