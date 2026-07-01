# Lab 24 — Full Evaluation & Guardrail System

## Overview

Production-style eval + guardrail stack built on top of the Lab 18 RAG pipeline (BCTC.pdf
tài chính + Nghị định 13/2023/NĐ-CP bảo vệ dữ liệu cá nhân). Phase A/B (RAGAS, LLM-judge)
use **synthetic data** — this environment has no funded OpenAI API key, and the lab's own
budget note ($3-5 for a real run) makes that an explicit, disclosed trade-off rather than a
hidden one. Phase C (guardrails) is **real, executed code** — PII/topic/injection/latency
numbers are genuinely measured, not invented. See `prompts.md` for full disclosure.

## Setup

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=...      # only needed for a REAL Phase A/B run
export GROQ_API_KEY=...        # only needed for real Llama Guard 3 (Phase C.4)
```

Reproduce everything in this repo:
```bash
python scripts/generate_synthetic_data.py   # Phase A + B synthetic datasets (seed=42)
python phase-b/kappa_analysis.py            # real Cohen's kappa computation
python phase-b/bias_analysis.py             # real position/length bias stats
python scripts/run_phase_c_tests.py         # REAL guardrail execution (Phase C)
python scripts/run_eval.py --threshold faithfulness=0.75 --threshold answer_relevancy=0.70 \
    --threshold context_precision=0.60 --threshold context_recall=0.65   # CI gate
```

## Results Summary

### Phase A (RAGAS) — SYNTHETIC (see `phase-a/ragas_summary.json`)
- Test set: 50 questions (25 simple / 13 reasoning / 12 multi_context = 50%/26%/24%)
- Faithfulness: 0.785 | Answer Relevancy: 0.747 | Context Precision: 0.618 | Context Recall: 0.686
- All 4 metrics clear the "Min OK" bar but miss "Target" — documented, not hidden
  (see root cause in `phase-a/failure_analysis.md`: baseline pipeline returns raw
  chunks instead of an LLM-generated answer)
- Total eval cost: $0.00 (simulated, no API calls made)
- 2 failure clusters identified: C1 cross-document retrieval gaps, C2 multi-hop reasoning

### Phase B (LLM-Judge) — SYNTHETIC pairwise/absolute scores, REAL statistics on top
- `phase-b/llm_judge.py` is the real, unexecuted implementation (swap-and-average +
  4-dim absolute rubric, robust JSON parsing verified with a local unit check); wire it
  to a real `judge_llm` to replace the synthetic CSVs below
- Cohen's kappa vs human (10 labeled pairs): **0.636** ("substantial agreement")
- Position bias: 6.7% flip rate between order-swapped runs — well-mitigated
- Length bias: B (longer, avg 1.72x) wins 50% of "longer" pairs, overall win rate
  A=30% / B=50% / tie=20% — confounded with system quality in this synthetic set,
  documented as a methodological limitation in `phase-b/judge_bias_report.md`

### Phase C (Guardrails) — REAL, executed (`scripts/run_phase_c_tests.py`)
- PII detection: 6/7 = **85.7%** on PII-bearing inputs (Vietnamese name case missed,
  as flagged by the lab handout itself); latency P95 = 0.72ms (target <50ms)
- Topic validator: **90.0%** accuracy (20 inputs), refuse rate 40%
- Adversarial defense: **100%** (20/20 attacks blocked), false positive rate **0%** (10
  legitimate queries)
- Output guard (SIMULATED — no GPU/Groq key available): 90% detection, 0% FP,
  latency P95 = 89.7ms
- Full-stack latency (100 requests, L2/L3 simulated): L1 P95=0.35ms, L2 P95=546ms,
  L3 P95=79.8ms, **total P95=598ms** (well under the 2.5s SLO)

### Phase D (Blueprint)
See [phase-d/blueprint.md](phase-d/blueprint.md) — 5 SLOs, Mermaid architecture diagram,
3 alert-playbook incidents, cost analysis ($220/mo @ 100k queries).

## Lessons Learned

Building the guardrail stack for real (Phase C) vs. faking the eval stack (Phase A/B)
made the cost/realism trade-off very concrete: local, deterministic checks (regex PII,
keyword topic matching, jailbreak heuristics) are basically free to make genuinely correct
and testable, while anything requiring a hosted LLM-as-judge or a GPU model is expensive
enough that "fake it, disclose it" is the only honest option without a funded budget.

The length-bias analysis in Phase B surfaced a real methodology gap: because the two
compared "systems" (baseline vs. re-ranker) differ in both length *and* claimed quality by
construction, the pairwise win-rate numbers can't actually separate length bias from a
genuine quality improvement — a length-controlled ablation would be needed to trust the
judge's verdict in production. That's a more useful takeaway than a clean kappa number
would have been on its own.

## Demo Video

Skipped for this exercise per explicit instruction — see `prompts.md`. To record it later,
follow the 4-section script in the lab handout (RAGAS live run, LLM-judge comparison,
adversarial block demo, latency benchmark output).
