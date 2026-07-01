"""Quantifies position bias and length bias in pairwise_results.csv.

Run: python phase-b/bias_analysis.py
Numbers printed here are the ones quoted in judge_bias_report.md -- copy
this script's output if you regenerate the data and the report goes stale.
"""

import csv
from pathlib import Path

HERE = Path(__file__).parent


def main():
    with open(HERE / "pairwise_results.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    n = len(rows)

    # Bias 1: position bias -- does merely swapping answer order (run1 vs
    # order-swapped run2) change the winner, independent of content?
    flips = sum(1 for r in rows if r["run1_winner"] != r["run2_winner"])
    print(f"[Position bias] run1 vs run2 (order-swapped) disagree: {flips}/{n} = {flips/n:.1%}")

    # Bias 2: length bias -- does the longer answer win more often than chance?
    b_longer = [r for r in rows if len(r["answer_b"]) > len(r["answer_a"])]
    b_wins_when_longer = sum(1 for r in b_longer if r["winner_after_swap"] == "B")
    avg_len_a = sum(len(r["answer_a"]) for r in rows) / n
    avg_len_b = sum(len(r["answer_b"]) for r in rows) / n
    print(f"[Length bias] B longer in {len(b_longer)}/{n} pairs")
    print(f"[Length bias] B wins when longer: {b_wins_when_longer}/{len(b_longer)} = {b_wins_when_longer/len(b_longer):.1%}")
    print(f"[Length bias] avg len A={avg_len_a:.1f} chars, avg len B={avg_len_b:.1f} chars ({avg_len_b/avg_len_a:.2f}x)")

    dist = {label: sum(1 for r in rows if r["winner_after_swap"] == label) for label in ["A", "B", "tie"]}
    print(f"[Overall] winner_after_swap distribution: {dist}")


if __name__ == "__main__":
    main()
