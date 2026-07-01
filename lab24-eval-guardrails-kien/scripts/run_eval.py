"""CI eval gate: fails the build if RAGAS metrics drop below threshold.

In production this would call `ragas.evaluate()` against a live RAG pipeline.
Since CI here has no funded OpenAI key, it reads the last computed
`phase-a/ragas_summary.json` (see scripts/generate_synthetic_data.py) and
applies the same threshold logic a real run would use -- this is the piece
CI actually needs (the gate/exit-code behavior), independent of where the
numbers come from.

Usage:
    python scripts/run_eval.py --threshold faithfulness=0.85
    python scripts/run_eval.py --threshold faithfulness=0.85 --threshold answer_relevancy=0.70
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
SUMMARY_PATH = ROOT / "phase-a" / "ragas_summary.json"


def parse_thresholds(raw: list[str]) -> dict[str, float]:
    out = {}
    for item in raw:
        key, value = item.split("=")
        out[key] = float(value)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", action="append", default=[], help="metric=min_value")
    args = parser.parse_args()

    thresholds = parse_thresholds(args.threshold)
    if not thresholds:
        thresholds = {"faithfulness": 0.75, "answer_relevancy": 0.70, "context_precision": 0.60, "context_recall": 0.65}

    if not SUMMARY_PATH.exists():
        print(f"ERROR: {SUMMARY_PATH} not found. Run scripts/generate_synthetic_data.py "
              "(or a real RAGAS eval) first.")
        sys.exit(1)

    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))

    failed = []
    print("RAG Eval Gate")
    print("=" * 40)
    for metric, min_value in thresholds.items():
        score = summary.get(metric)
        if score is None:
            print(f"  ? {metric}: not found in summary")
            failed.append(metric)
            continue
        ok = score >= min_value
        marker = "PASS" if ok else "FAIL"
        print(f"  [{marker}] {metric}: {score:.4f} (threshold {min_value})")
        if not ok:
            failed.append(metric)

    print("=" * 40)
    if failed:
        print(f"Eval gate FAILED: {', '.join(failed)} below threshold.")
        sys.exit(1)
    print("Eval gate PASSED.")
    sys.exit(0)


if __name__ == "__main__":
    main()
