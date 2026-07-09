"""
eval/compare_runs.py

Diff two RAGAS result JSON files to see whether a change helped or hurt.

Usage:
    python eval/compare_runs.py eval/results/baseline.json eval/results/latest.json
"""

import json
import sys


def compare(path_a: str, path_b: str) -> None:
    with open(path_a) as f:
        a = json.load(f)
    with open(path_b) as f:
        b = json.load(f)

    print(f"\nComparing:\n  A: {path_a}\n  B: {path_b}\n")
    print(f"{'Metric':<25s} {'A':>8s} {'B':>8s} {'Delta':>8s}")
    print("-" * 55)

    for metric in a["scores"]:
        va = a["scores"][metric]
        vb = b["scores"].get(metric, 0)
        delta = vb - va
        indicator = "▲" if delta > 0.01 else ("▼" if delta < -0.01 else "→")
        print(f"  {metric:<23s} {va:>8.4f} {vb:>8.4f} {indicator} {delta:+.4f}")

    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python eval/compare_runs.py <file_a.json> <file_b.json>")
        sys.exit(1)
    compare(sys.argv[1], sys.argv[2])
