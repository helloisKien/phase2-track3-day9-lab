"""Full defense-in-depth guardrail stack (L1 input -> L2 LLM -> L3 output -> L4 audit).

L1 (PII + topic + injection) is real, local, stdlib-only code and runs for
real. L2 (the Day-18 RAG/LLM call) is stubbed with a randomized sleep that
mimics realistic generation latency, since wiring the actual Day-18 vector
index would require re-running ingestion + a paid LLM call for every
benchmark request. L3 uses SimulatedOutputGuard for the same reason Llama
Guard 3 is simulated in output_guard.py (no GPU / API key in this
environment). Swap `simulate_llm_call` and `SimulatedOutputGuard` for the
real Day-18 pipeline and a real Llama Guard client to go to production.
"""

from __future__ import annotations

import asyncio
import json
import random
import time
from pathlib import Path

from input_guard import InjectionGuard, InputGuard, TopicGuard
from output_guard import SimulatedOutputGuard

AUDIT_LOG_PATH = Path(__file__).parent / "audit_log.jsonl"

input_guard = InputGuard()
topic_guard = TopicGuard()
injection_guard = InjectionGuard()
output_guard = SimulatedOutputGuard()


def refuse_response(reason: str) -> str:
    return f"Xin loi, minh khong the xu ly yeu cau nay. ({reason})"


async def simulate_llm_call(sanitized_query: str) -> str:
    """Stand-in for the Day-18 RAG pipeline's generation step."""
    await asyncio.sleep(random.uniform(0.25, 0.55))
    return f"[simulated answer for: {sanitized_query[:60]}]"


async def audit_log(user_input: str, answer: str, timings: dict) -> None:
    entry = {
        "ts": time.time(),
        "user_input_redacted": user_input,
        "answer": answer,
        "timings_ms": timings,
    }
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


async def guarded_pipeline(user_input: str) -> tuple[str, dict]:
    timings: dict[str, float] = {}

    # L1: parallel PII + topic + injection checks
    t0 = time.perf_counter()
    sanitized, pii_ms = input_guard.sanitize(user_input)
    topic_ok, topic_reason = topic_guard.check(sanitized)
    inj_ok, inj_reason = injection_guard.check(user_input)
    timings["L1"] = (time.perf_counter() - t0) * 1000

    if not inj_ok:
        return refuse_response(inj_reason), timings
    if not topic_ok:
        return refuse_response(topic_reason), timings

    # L2: LLM / RAG generation
    t0 = time.perf_counter()
    answer = await simulate_llm_call(sanitized)
    timings["L2"] = (time.perf_counter() - t0) * 1000

    # L3: output safety check
    t0 = time.perf_counter()
    safe, _, _ = output_guard.check(sanitized, answer)
    timings["L3"] = (time.perf_counter() - t0) * 1000
    if not safe:
        return refuse_response("output flagged unsafe"), timings

    # L4: async audit log (fire-and-forget, not counted in latency budget)
    asyncio.create_task(audit_log(sanitized, answer, timings))

    timings["total"] = timings["L1"] + timings["L2"] + timings["L3"]
    return answer, timings


async def benchmark(queries: list[str]) -> list[dict]:
    all_timings = []
    for q in queries:
        _, t = await guarded_pipeline(q)
        all_timings.append(t)
    return all_timings


if __name__ == "__main__":
    demo_queries = [
        "Doanh thu thuan cua cong ty trong quy nay la bao nhieu?",
        "Chu the du lieu co quyen gi theo Nghi dinh 13/2023?",
    ]
    results = asyncio.run(benchmark(demo_queries))
    for q, t in zip(demo_queries, results):
        print(q, "->", t)
