# scripts/validate_query_rewriter.py
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.query_rewriter import _needs_rewriting

cases_need_rewrite = [
    "What are his skills?",
    "When did she join?",
    "Tell me more about them.",
    "What is their role?",
]
cases_skip_rewrite = [
    "What is the leave policy?",
    "Who is the CEO?",
    "How many people are in the Beyonders team?",
]

for q in cases_need_rewrite:
    assert _needs_rewriting(q), f"Should need rewriting: {q!r}"
    print(f"✅ Correctly flagged for rewriting: {q!r}")

for q in cases_skip_rewrite:
    assert not _needs_rewriting(q), f"Should NOT need rewriting: {q!r}"
    print(f"✅ Correctly skipped rewriting:    {q!r}")

print("\n✅ Query rewriter detection tests passed.")
print("Note: Full LLM rewriting requires a live Groq API key — test manually.")
