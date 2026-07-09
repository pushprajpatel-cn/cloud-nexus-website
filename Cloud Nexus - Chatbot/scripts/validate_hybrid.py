"""Test that hybrid retrieval surfaces name-exact-match docs above fuzzy matches."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_core.documents import Document
from vector_store.bm25_store import BM25Store
from vector_store.hybrid_retriever import _reciprocal_rank_fusion

docs = [
    Document(page_content="Name: Yash Singh\nJob Title: CTO", metadata={"source_type": "employee", "name": "Yash Singh"}),
    Document(page_content="Name: Aryan Patel\nJob Title: BDA", metadata={"source_type": "employee", "name": "Aryan Patel"}),
    Document(page_content="Team Roster: Founders Office", metadata={"source_type": "team_roster"}),
    Document(page_content="Leave Policy: 18 days annual leave", metadata={"source_type": "company_document"}),
]

bm25 = BM25Store(docs)
results = bm25.search("Yash Singh", k=4)

assert len(results) > 0, "BM25 returned no results"
assert "Yash Singh" in results[0][0].page_content, (
    f"Expected Yash Singh as top BM25 result, got: {results[0][0].page_content[:60]}"
)
print(f"✅ BM25 top result: {results[0][0].page_content[:60]!r}  score={results[0][1]:.4f}")

# Test RRF
vector_results = [(docs[0], 0.9), (docs[2], 0.7), (docs[1], 0.5)]
bm25_results   = [(docs[0], 1.0), (docs[1], 0.8), (docs[3], 0.3)]
fused = _reciprocal_rank_fusion([vector_results, bm25_results])
assert fused[0][0].page_content == docs[0].page_content, "RRF top doc should be Yash Singh (top in both)"
print(f"✅ RRF top result: {fused[0][0].page_content[:60]!r}")
print("\n✅ Hybrid search validation passed.")
