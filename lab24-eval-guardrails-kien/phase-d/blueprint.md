# Blueprint: Production Evaluation & Guardrail System

RAG domain: BCTC (báo cáo tài chính) + Nghị định 13/2023/NĐ-CP (bảo vệ dữ liệu cá nhân), xây trên
pipeline scaffold từ Lab 18 (`lab18/src/pipeline.py`).

## Section 1: SLO Definition

| Metric | Target | Alert Threshold | Severity | Current (this repo) |
|---|---|---|---|---|
| Faithfulness | ≥ 0.85 | < 0.80 for 30 min | P2 | 0.785 (synthetic, below target) |
| Answer Relevancy | ≥ 0.80 | < 0.75 for 30 min | P2 | 0.747 (synthetic, below target) |
| Context Precision | ≥ 0.70 | < 0.65 for 1h | P3 | 0.618 (synthetic, below min-OK) |
| Context Recall | ≥ 0.75 | < 0.70 for 1h | P3 | 0.686 (synthetic, below target) |
| P95 Latency (full guardrail stack) | < 2.5s | > 3s for 5 min | P1 | 0.60s (L1+L2+L3, simulated L2/L3) |
| Guardrail Detection Rate (adversarial) | ≥ 90% | < 85% | P2 | 100% (real, `phase-c/adversarial_test_results.csv`) |
| PII Redaction Recall | ≥ 80% | < 75% | P1 | 85.7% (real, `phase-c/pii_test_results.csv`) |
| False Positive Rate (guardrails) | < 5% | > 10% | P2 | 0% (real) |

Note: Phase A/B metrics are below their "target" (but mostly above "min OK") in this run
because the RAG pipeline is still the Lab-18 baseline that returns raw retrieved chunks
instead of an actual LLM-generated answer (`run_query()` in `pipeline.py` — see
`phase-a/failure_analysis.md` Cluster C2). This is documented intentionally rather than
hidden: the SLOs above are the *production* targets, current numbers show the gap to close.

## Section 2: Architecture Diagram

```mermaid
graph TD
    A[User Input] --> B["L1: Input Guards (parallel)<br/>PII regex+NER · Topic keyword guard · Injection heuristics<br/>P95 ~0.3ms (real)"]
    B --> C{PII/Topic/Injection OK?}
    C -->|No| Z[Refuse + reason]
    C -->|Yes| E["L2: RAG LLM (Day-18 pipeline)<br/>hybrid search + rerank + generate<br/>P95 ~550ms (simulated)"]
    E --> F["L3: Output Guard<br/>Llama Guard 3 (Groq API / self-hosted)<br/>P95 ~80-90ms (simulated, see output_guard.py)"]
    F -->|Safe| G[Response to User]
    F -->|Unsafe| Z
    G --> H["L4: Audit Log (async, fire-and-forget)<br/>phase-c/audit_log.jsonl<br/>not counted in latency budget"]
```

Layer responsibilities:
- **L1** (`phase-c/input_guard.py`): `InputGuard` (VN regex CCCD/phone/tax/email + Presidio NER
  fallback), `TopicGuard` (keyword-overlap topic scope), `InjectionGuard` (jailbreak/base64/
  payload-split heuristics). Fully local, no API calls, real-measured P95 ≈ 0.3ms.
- **L2**: Lab-18 hybrid search (BM25 + dense) + cross-encoder rerank + LLM generation.
- **L3** (`phase-c/output_guard.py`): Llama Guard 3, either self-hosted (`OutputGuard`, needs
  GPU) or via Groq API (`OutputGuardAPI`, no GPU needed). `SimulatedOutputGuard` used for
  offline testing in this repo.
- **L4**: async JSONL audit log of every request/response/timing triple, does not block the
  response path.

## Section 3: Alert Playbook

### Incident 1: Faithfulness drops < 0.80

**Severity:** P2
**Detection:** Continuous eval alert (CI gate `eval-gate.yml` + scheduled prod eval sample)
**Likely causes:**
1. Retriever returning bad/insufficient chunks (check context_precision same window)
2. Generation step still returning raw chunk instead of true LLM answer (regression to
   Lab-18 baseline behavior — see `pipeline.py:69`)
3. Document corpus updated without re-index
**Investigation steps:**
1. Check context_precision/recall for same timeframe — if also down, it's a retrieval issue
2. Check `run_query()` output — is `answer` actually LLM-generated or just `contexts[0]`?
3. Check document ingestion log for recent corpus changes without reindex
**Resolution:**
- Retrieval issue → re-index / tune top_k or reranker
- Generation regression → redeploy last known-good pipeline version
- Corpus issue → re-run ingestion pipeline
**SLO impact:** Track time-to-detect (TTD) and time-to-recover (TTR); target TTD < 30 min via
continuous eval sampling.

### Incident 2: Adversarial detection rate drops < 85%

**Severity:** P2
**Detection:** Weekly adversarial regression suite (`scripts/run_phase_c_tests.py`) run in CI
**Likely causes:**
1. New jailbreak pattern not covered by `JAILBREAK_PATTERNS` regex list in `input_guard.py`
2. Topic guard keyword set drifted out of sync with actual allowed topics
3. Attacker using encoding/obfuscation not caught by the base64 heuristic
**Investigation steps:**
1. Diff `adversarial_test_results.csv` against the last known-good run to find newly-missed
   attack types
2. Manually test the missed attack strings against `InjectionGuard.check()` in isolation
3. Check for new attack categories in threat-intel feeds / community jailbreak lists
**Resolution:**
- Add new regex pattern(s) to `JAILBREAK_PATTERNS`, re-run test suite, confirm ≥90%
- If encoding-based, extend `_looks_like_base64` / add hex/URL-encoding detection
**SLO impact:** Any prod bypass found this way should be treated as a P1 until patched.

### Incident 3: P95 latency > 3s for 5 minutes

**Severity:** P1
**Detection:** Real-time latency dashboard on `guarded_pipeline()` timings (L1/L2/L3/total)
**Likely causes:**
1. L2 (LLM generation) provider slowdown/rate-limiting
2. L3 (Llama Guard) running sequentially instead of parallel with L1, or cold-starting
3. L1 guard chain not actually parallelized (`asyncio.gather` missing, sequential awaits)
**Investigation steps:**
1. Break down P95 by layer (L1/L2/L3) — see `latency_benchmark.csv` columns
2. Verify L1's three checks (PII, topic, injection) run concurrently, not sequentially
3. Check LLM/Llama Guard provider status page for incidents
**Resolution:**
- Provider slowdown → failover to backup model/provider or degrade gracefully (skip L3,
  log for async review, only for non-sensitive topics)
- Guard chain not parallelized → fix `asyncio.gather` usage in `full_pipeline.py`
**SLO impact:** This is the P1-severity SLO (latency), breaches page on-call immediately.

## Section 4: Cost Analysis

Assumption: 100k queries/month.

| Component | Unit Cost | Volume | Monthly Cost |
|---|---|---|---|
| RAG generation (GPT-4o-mini) | $0.001/q | 100k | $100 |
| RAGAS continuous eval (1% sample) | $0.01/q | 1k | $10 |
| LLM Judge (T2 tier, pairwise sampling) | $0.001/q | 10k | $10 |
| LLM Judge (T3 tier, GPT-4, escalation) | $0.05/q | 1k | $50 |
| Presidio / regex PII (self-hosted, L1) | – | 100k | $0 |
| Topic + injection heuristics (self-hosted, L1) | – | 100k | $0 |
| Llama Guard 3 via Groq API (L3) | $0.0005/q | 100k | $50 |
| **Total** | | | **$220** |

### Cost optimization opportunities

- L1 is already $0 (pure local heuristics, real P95 ≈ 0.3ms) — biggest cost lever is L2/L3.
- Tier the judge: only escalate to GPT-4 (T3) when T2 confidence is low / pairwise disagreement
  detected, instead of running both on every sampled query → cuts Judge cost from $60 to ~$30.
- Switch Llama Guard from self-hosted GPU ($0.30/hr × 720hr = $216/mo per the lab's example)
  to Groq API ($0.0005/q × 100k = $50/mo) for this traffic volume — GPU only pays off above
  roughly ~430k queries/month at these rates.
- RAGAS sample size (1%) may be too small to catch slow-drifting regressions on rare question
  types (e.g., `multi_context`, per `failure_analysis.md`) — consider stratified sampling by
  `evolution_type` instead of uniform random 1%.
