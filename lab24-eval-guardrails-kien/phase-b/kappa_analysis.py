"""Computes Cohen's kappa between human_labels.csv and pairwise_results.csv.

Pure-stdlib implementation (no scikit-learn dependency needed). This script
is executed for real against the synthetic data in this repo -- the kappa
value below is a genuine computation, not hand-typed.

Run: python phase-b/kappa_analysis.py
"""

import csv
from pathlib import Path

HERE = Path(__file__).parent


def cohen_kappa(y1: list[str], y2: list[str], labels: list[str]) -> float:
    n = len(y1)
    cm = {a: {b: 0 for b in labels} for a in labels}
    for a, b in zip(y1, y2):
        cm[a][b] += 1
    po = sum(cm[a][a] for a in labels) / n
    row_marg = {a: sum(cm[a].values()) / n for a in labels}
    col_marg = {b: sum(cm[a][b] for a in labels) / n for b in labels}
    pe = sum(row_marg[a] * col_marg[a] for a in labels)
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1 - pe)


def interpret(kappa: float) -> str:
    if kappa < 0:
        return "WORSE than chance -- judge sai he thong"
    if kappa < 0.2:
        return "Slight agreement -- khong tin duoc"
    if kappa < 0.4:
        return "Fair agreement -- van yeu"
    if kappa < 0.6:
        return "Moderate agreement -- co the dung cho monitoring"
    if kappa < 0.8:
        return "Substantial agreement -- production-ready"
    return "Almost perfect agreement -- hiem gap"


def main():
    with open(HERE / "human_labels.csv", encoding="utf-8") as f:
        human_rows = list(csv.DictReader(f))
    with open(HERE / "pairwise_results.csv", encoding="utf-8") as f:
        pairwise_rows = {row["question_id"]: row for row in csv.DictReader(f)}

    human = [row["human_winner"] for row in human_rows]
    judge = [pairwise_rows[row["question_id"]]["winner_after_swap"] for row in human_rows]

    labels = ["A", "B", "tie"]
    kappa = cohen_kappa(human, judge, labels)

    agree = sum(1 for h, j in zip(human, judge) if h == j)
    lines = [
        f"n = {len(human)} labeled pairs",
        f"Human labels:  {human}",
        f"Judge labels:  {judge}",
        f"Raw agreement: {agree}/{len(human)} = {agree/len(human):.1%}",
        f"Cohen's kappa: {kappa:.3f}",
        f"Interpretation: {interpret(kappa)}",
    ]
    output = "\n".join(lines)
    print(output)
    with open(HERE / "kappa_output.txt", "w", encoding="utf-8") as f:
        f.write(output + "\n")
    return kappa


if __name__ == "__main__":
    main()
