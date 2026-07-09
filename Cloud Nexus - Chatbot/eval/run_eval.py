"""
eval/run_eval.py

Runs RAGAS evaluation over the ground truth set and prints a report.

Usage:
    python eval/run_eval.py

Outputs:
    - Console table of per-metric scores
    - eval/results/latest.json  (machine-readable, for tracking over time)

Metrics used:
    context_precision  : were the retrieved chunks actually useful?
    context_recall     : were all necessary chunks retrieved?
    faithfulness       : does the answer stay grounded in context?
    answer_relevancy   : does the answer actually address the question?
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import (
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )
except ImportError as e:
    print("Error: RAGAS dependencies not installed.")
    print("Please run: pip install ragas>=0.1.7 datasets>=2.14.0")
    sys.exit(1)

# Project imports
from langchain_core.messages import HumanMessage
from agents.graph import get_chat_workflow
from agents.state import AgentState

GROUND_TRUTH_PATH = Path(__file__).parent / "ground_truth.json"
RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


def _run_pipeline(question: str) -> tuple[str, list[str]]:
    """
    Run one question through the full RAG pipeline.

    Returns
    -------
    (answer: str, contexts: list[str])
    contexts is the list of retrieved chunk contents passed to the LLM.
    """
    workflow = get_chat_workflow()
    
    state: AgentState = {
        "messages": [HumanMessage(content=question)],
    }
    
    result = workflow.invoke(state)
    answer = result.get("final_response", "")
    contexts = [doc.page_content for doc in result.get("retrieved_docs", [])]
    return answer, contexts


def main() -> None:
    with open(GROUND_TRUTH_PATH) as f:
        ground_truth_data = json.load(f)

    questions, answers, contexts, references = [], [], [], []

    print(f"Running eval over {len(ground_truth_data)} questions...\n")
    for i, item in enumerate(ground_truth_data, 1):
        q = item["question"]
        print(f"[{i:02d}/{len(ground_truth_data)}] {q[:70]}")
        answer, ctx = _run_pipeline(q)
        questions.append(q)
        answers.append(answer)
        contexts.append(ctx)
        references.append(item["ground_truth"])

    dataset = Dataset.from_dict({
        "question": questions,
        "answer": answers,
        "contexts": contexts,
        "ground_truth": references,
    })

    print("\nRunning RAGAS evaluation...")
    try:
        scores = evaluate(
            dataset,
            metrics=[context_precision, context_recall, faithfulness, answer_relevancy],
        )
    except Exception as e:
        print(f"\nError during RAGAS evaluation: {e}")
        print("Note: RAGAS requires specific LLM/embedding configurations.")
        print("Ensure your GROQ_API_KEY is set and the models are compatible.")
        sys.exit(1)

    # Print results table
    print("\n" + "=" * 60)
    print("RAGAS EVALUATION RESULTS")
    print("=" * 60)
    scores_dict = scores.to_pandas().mean().to_dict()
    for metric, score in scores_dict.items():
        bar = "█" * int(score * 20)
        print(f"  {metric:<25s} {score:.4f}  {bar}")
    print("=" * 60)

    # Save results
    result_path = RESULTS_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_path, "w") as f:
        json.dump({"timestamp": datetime.now().isoformat(), "scores": scores_dict}, f, indent=2)
    print(f"\nResults saved to {result_path}")

    # Also write/overwrite latest.json for easy diffing
    with open(RESULTS_DIR / "latest.json", "w") as f:
        json.dump({"timestamp": datetime.now().isoformat(), "scores": scores_dict}, f, indent=2)


if __name__ == "__main__":
    main()
