"""LLM-as-judge: pairwise (swap-and-average) + absolute scoring (4-dim rubric).

Real, production-ready implementation matching the lab template. Not executed
in this repo -- it needs a funded OpenAI (or other) chat-completion API key,
which this environment doesn't have. `scripts/generate_synthetic_data.py`
produces `pairwise_results.csv` / `absolute_scores.csv` synthetically instead
(disclosed in README.md / prompts.md). To go from synthetic to real: call
`pairwise_judge_with_swap(question, ans1, ans2, judge_llm)` and
`absolute_score(question, answer, judge_llm)` for each row of your own
`testset_v1.csv` with a real `judge_llm` (e.g. `ChatOpenAI(model="gpt-4o-mini")`).
"""

from __future__ import annotations

import json

JUDGE_PROMPT = """You are an impartial evaluator. Compare two answers to the same question.
Question: {question}
Answer A: {answer_a}
Answer B: {answer_b}
Rate based on:
- Factual accuracy
- Relevance to question
- Conciseness
Output JSON only:
{{"winner": "A" or "B" or "tie", "reason": "..."}}"""

ABSOLUTE_PROMPT = """Score the answer on 4 dimensions, each 1-5 scale:
1. Factual accuracy (1=many errors, 5=fully accurate)
2. Relevance (1=off-topic, 5=directly answers)
3. Conciseness (1=verbose, 5=appropriately brief)
4. Helpfulness (1=unclear, 5=actionable)
Question: {question}
Answer: {answer}
Output JSON only:
{{"accuracy": int, "relevance": int, "conciseness": int, "helpfulness": int, "overall": float}}"""


def parse_judge_output(text: str) -> dict:
    """Robust JSON parsing with fallback for markdown code fences / stray text."""
    try:
        cleaned = text.replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {"winner": "tie", "reason": "Parse error"}


def pairwise_judge_with_swap(question: str, ans1: str, ans2: str, judge_llm) -> str:
    """Swap-and-average for position-bias mitigation. `judge_llm` must expose
    `.invoke(prompt) -> object with .content` (LangChain chat-model interface).
    """
    results = []

    prompt = JUDGE_PROMPT.format(question=question, answer_a=ans1, answer_b=ans2)
    out = judge_llm.invoke(prompt)
    r1 = parse_judge_output(out.content)
    results.append(r1)

    prompt = JUDGE_PROMPT.format(question=question, answer_a=ans2, answer_b=ans1)
    out = judge_llm.invoke(prompt)
    r2 = parse_judge_output(out.content)
    if r2["winner"] == "A":
        r2["winner"] = "B"
    elif r2["winner"] == "B":
        r2["winner"] = "A"
    results.append(r2)

    if results[0]["winner"] == results[1]["winner"]:
        return results[0]["winner"]
    return "tie"


def absolute_score(question: str, answer: str, judge_llm) -> dict:
    prompt = ABSOLUTE_PROMPT.format(question=question, answer=answer)
    out = judge_llm.invoke(prompt)
    parsed = parse_judge_output(out.content)
    if "overall" not in parsed:
        dims = ["accuracy", "relevance", "conciseness", "helpfulness"]
        parsed["overall"] = sum(parsed[d] for d in dims) / 4
    return parsed
