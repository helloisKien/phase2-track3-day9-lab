# Judge Bias Observations Report

> Numbers below are computed for real by `phase-b/bias_analysis.py` against
> `pairwise_results.csv` (synthetic pairwise judge data, seed=42 — see README.md).
> Raw output saved at `phase-b/bias_output.txt`.

## Bias 1: Position bias

**Method:** for each of the 30 pairs, compare `run1_winner` (original order) vs
`run2_winner` (order swapped, already flip-normalized back to A/B/tie space). If
swap-and-average is working, these should agree except for genuine judge noise.

| Metric | Value |
|---|---|
| Pairs where run1 and run2 disagree | 2 / 30 |
| Flip rate | **6.7%** |

**Interpretation:** low flip rate (6.7%) — the swap-and-average protocol is doing its
job; residual disagreement is small and gets correctly downgraded to `tie` by the
aggregation rule, rather than silently picking whichever position happened to be
evaluated first. This is a healthy number (rule of thumb: <10% flip rate = position
bias is well-mitigated).

## Bias 2: Length bias

**Method:** compare answer length (chars) between A (baseline RAG) and B (RAG +
re-ranker, which in this synthetic set is deliberately written to have longer,
more elaborated answers). Check whether B wins disproportionately more often when
it is the longer answer.

| Metric | Value |
|---|---|
| Pairs where B is longer than A | 30 / 30 (100%) |
| B wins when longer | 15 / 30 = **50.0%** |
| Avg length A | 81.0 chars |
| Avg length B | 139.0 chars (**1.72x** longer) |
| Overall `winner_after_swap` distribution | A=9 (30%), B=15 (50%), tie=6 (20%) |

**Interpretation:** B is *always* longer in this set (by construction — B represents
the "RAG + re-ranker" variant with more elaborate, cited answers), and wins the
pairwise comparison in 50% of those cases — i.e., B does *not* win a majority of
"longer" pairs outright, but B's overall win rate (50%) is still notably higher
than A's (30%), which is consistent with *either* (a) B genuinely being a better
system, or (b) the judge rewarding length/detail independent of correctness. With
length and quality fully confounded in this synthetic setup (B is systematically
both longer *and* the "better" system by design), this report **cannot cleanly
separate the two effects** — this is itself the main methodological lesson: a real
bias study needs a control set where answer length is varied independently of
answer quality (e.g., truncate/pad answers artificially) to isolate length bias
from genuine quality differences.

## Conclusion / mitigation strategy

1. **Position bias** is already well-controlled by swap-and-average (6.7% flip
   rate) — keep this in the pipeline, no further action needed.
2. **Length bias** cannot be ruled out from this data because length correlates
   with the system variant being tested. Next step: re-run pairwise judging with
   a length-controlled ablation (same content, pad the shorter answer to match
   length, or truncate the longer one) to isolate length bias from real quality
   gains before trusting absolute win rates.
3. Until the length-controlled ablation is done, treat the judge's win-rate gap
   (B=50% vs A=30%) as an **upper bound** on B's true quality advantage, and cross-
   check with the human-calibration kappa (`kappa_analysis.py` → κ=0.636,
   "substantial agreement") and RAGAS metrics (Phase A) before shipping the
   re-ranker change.
