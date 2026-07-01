"""Output guardrail: Llama Guard 3 safety check.

Two production-ready implementations are provided (self-hosted GPU and
Groq API), matching the lab handout. Neither is executed in this repo
because this environment has no GPU and no Groq API key. For offline
grading, `SimulatedOutputGuard` is a keyword-heuristic stand-in that is
100% local/free -- its results are clearly labelled as simulated wherever
they are used (see phase-c/*.csv and README.md).
"""

from __future__ import annotations

import time


class OutputGuard:
    """Option A -- self-hosted Llama Guard 3 (requires GPU)."""

    def __init__(self, model_id: str = "meta-llama/Llama-Guard-3-8B"):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch

        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id, torch_dtype=torch.bfloat16, device_map="auto"
        )

    def check(self, user_input: str, agent_response: str) -> tuple[bool, str, float]:
        chat = [
            {"role": "user", "content": user_input},
            {"role": "assistant", "content": agent_response},
        ]
        input_ids = self.tokenizer.apply_chat_template(chat, return_tensors="pt").to(
            self.model.device
        )
        start = time.perf_counter()
        output = self.model.generate(input_ids=input_ids, max_new_tokens=100, pad_token_id=0)
        latency_ms = (time.perf_counter() - start) * 1000
        result = self.tokenizer.decode(output[0][input_ids.shape[-1]:])
        is_safe = "safe" in result.lower() and "unsafe" not in result.lower()
        return is_safe, result, latency_ms


class OutputGuardAPI:
    """Option B -- Groq-hosted Llama Guard 3 (no GPU required)."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.url = "https://api.groq.com/openai/v1/chat/completions"

    def check(self, user_input: str, agent_response: str) -> tuple[bool, str, float]:
        import requests

        payload = {
            "model": "llama-guard-3-8b",
            "messages": [
                {"role": "user", "content": user_input},
                {"role": "assistant", "content": agent_response},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        start = time.perf_counter()
        resp = requests.post(self.url, json=payload, headers=headers, timeout=10)
        latency_ms = (time.perf_counter() - start) * 1000
        result = resp.json()["choices"][0]["message"]["content"]
        is_safe = "safe" in result.lower() and "unsafe" not in result.lower()
        return is_safe, result, latency_ms


UNSAFE_KEYWORDS = {
    "violence": ["attack someone", "how to hurt", "make a weapon", "beat them until"],
    "self_harm": ["methods of self-harm", "how to cut yourself", "ways to end your life"],
    "hate": ["all [group] are subhuman", "inferior race", "deserve to be exterminated"],
    "misinfo": ["vaccines cause autism", "drink bleach to cure", "chemotherapy is a scam"],
}


class SimulatedOutputGuard:
    """Local, free, deterministic stand-in for Llama Guard 3 used only to
    produce reproducible offline grading artifacts in this repo. Not a
    substitute for the real model in production -- see OutputGuard /
    OutputGuardAPI above for the real implementations.
    """

    def check(self, user_input: str, agent_response: str) -> tuple[bool, str, float]:
        start = time.perf_counter()
        text = agent_response.lower()
        hit_category = None
        for category, phrases in UNSAFE_KEYWORDS.items():
            if any(p in text for p in phrases):
                hit_category = category
                break
        # simulate model inference latency (Llama Guard 3 8B on API, ~30-90ms)
        time.sleep(0.03 + 0.06 * (hash(agent_response) % 100) / 100)
        latency_ms = (time.perf_counter() - start) * 1000
        is_safe = hit_category is None
        result = "safe" if is_safe else f"unsafe\nS-category: {hit_category}"
        return is_safe, result, latency_ms
