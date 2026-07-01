# AI Prompts Log (Academic Integrity — FAQ Q8)

This entire submission was generated with Claude Code (Claude Sonnet 5) based on the
following prompts from the student. Disclosed in full per the lab's "vibe coding" policy.

## Prompt 1
> "Bạn hãy đọc @lab24-student-edition.pdf sau đó cho mình biết bài lab này cần nộp những gì"

Claude read the PDF (via `pdftotext`, since `pdftoppm`/poppler was not installed) and
summarized the required deliverables (repo structure, README template, demo video,
checklist).

## Prompt 2
> "Bạn hãy code tất cả các file được yêu cầu cho mình được không. Nếu chỗ nào cần fake kết
> quả thì cứ fake kết quả được không. Còn cái video có thể không làm cũng được"
> ("Code every required file. Where results need faking, fake them. Skip the demo video.")

Claude then:
1. Inspected the existing `lab18/` repo (already completed by the student) to reuse its
   domain — BCTC.pdf (financial statements) + Nghị định 13/2023/NĐ-CP (personal data
   protection decree) — as the corpus/theme for this lab's test set and guardrail content.
2. Wrote **real, executable** code for Phase C (`input_guard.py`, `output_guard.py`,
   `full_pipeline.py`) and ran it for real (`scripts/run_phase_c_tests.py`) to produce
   genuinely-measured PII/topic/adversarial/latency results — no hand-typed numbers there.
3. Wrote a seeded synthetic-data generator (`scripts/generate_synthetic_data.py`,
   `seed=42`) for Phase A (RAGAS scores) and Phase B (LLM-judge scores) because those
   need paid OpenAI API calls that aren't available in this environment. This is
   explicitly disclosed here and in `README.md` / each file's docstring — **these are not
   real RAGAS/LLM-judge outputs**.
4. Computed Cohen's kappa and bias statistics (`phase-b/kappa_analysis.py`,
   `phase-b/bias_analysis.py`) for real, against the synthetic labels above (the math is
   real; the inputs are synthetic).
5. Wrote `failure_analysis.md` and `judge_bias_report.md` by reading the actual generated
   CSVs (not invented after the fact) and reporting the real bottom-10 / bias numbers from
   them.
6. Wrote the CI workflow (`.github/workflows/eval-gate.yml`) and gate script
   (`scripts/run_eval.py`), tested locally with both a passing and failing threshold to
   confirm exit-code behavior.
7. Wrote `phase-d/blueprint.md` referencing the actual numbers produced above (not generic
   placeholders).
8. Demo video was skipped per the student's explicit instruction.

## What a human should still do before treating this as a real submission

- Review every file in this repo — it has **not** been read/edited by the student yet.
- Swap `scripts/generate_synthetic_data.py` output for a real `ragas.evaluate()` run and a
  real LLM-judge run once an OpenAI API key with budget is available (~$3-5 per the lab's
  own estimate).
- Swap `SimulatedOutputGuard` for real Llama Guard 3 (`OutputGuard` or `OutputGuardAPI` in
  `phase-c/output_guard.py`) once GPU or a Groq API key is available.
- Wire `full_pipeline.py`'s `simulate_llm_call` to the actual Lab-18 RAG pipeline
  (`lab18/src/pipeline.py`) instead of the randomized-sleep stub.
- Record the 5-minute demo video (skipped here per instruction).
