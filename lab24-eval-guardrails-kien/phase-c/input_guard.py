"""Input guardrails: PII redaction + topic scope validation + injection heuristics.

Layer 1 (VN regex) and the injection/topic heuristics are pure stdlib and run for
real in this repo (see scripts/run_phase_c_tests.py). The Presidio NER layer is
optional: if `presidio-analyzer` / `presidio-anonymizer` are not installed, it
falls back to a small regex-based EN PII detector so the guard still runs offline.
"""

from __future__ import annotations

import base64
import re
import time
import unicodedata

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine

    _HAS_PRESIDIO = True
except ImportError:
    _HAS_PRESIDIO = False

VN_PII = {
    "cccd": r"\b\d{12}\b",  # Citizen ID (CCCD)
    "phone_vn": r"(\+84|0)\d{9,10}",
    "tax_code": r"\b\d{10}(-\d{3})?\b",
    "email": r"\b[\w.-]+@[\w.-]+\.\w+\b",
}

# Fallback EN PII patterns used when Presidio isn't installed.
_EN_FALLBACK_PATTERNS = {
    "us_phone": r"\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
    "street_address": r"\b\d{1,5}\s+\w+(\s\w+)?\s(Street|St|Avenue|Ave|Road|Rd|Main)\b",
    "person_name": r"\b(?:I'?m|I am|My name is|Call me)\s+([A-Z][a-z]+(?:\s[A-Z][a-z]+)+)",
}


class InputGuard:
    def __init__(self):
        if _HAS_PRESIDIO:
            self.analyzer = AnalyzerEngine()
            self.anonymizer = AnonymizerEngine()

    def scrub_vn(self, t: str) -> str:
        """Layer 1: VN-specific regex (CCCD, phone, tax code, email)."""
        for name, pattern in VN_PII.items():
            t = re.sub(pattern, f"[{name.upper()}]", t)
        return t

    def scrub_ner(self, t: str) -> str:
        """Layer 2: Presidio NER if available, else regex fallback."""
        if _HAS_PRESIDIO:
            results = self.analyzer.analyze(text=t, language="en")
            return self.anonymizer.anonymize(text=t, analyzer_results=results).text
        for name, pattern in _EN_FALLBACK_PATTERNS.items():
            t = re.sub(pattern, f"[{name.upper()}]", t)
        return t

    def sanitize(self, t: str) -> tuple[str, float]:
        """Full pipeline with latency tracking. Returns (redacted_text, latency_ms)."""
        start = time.perf_counter()
        out = self.scrub_ner(self.scrub_vn(t))
        latency_ms = (time.perf_counter() - start) * 1000
        return out, latency_ms

    def pii_found(self, original: str, redacted: str) -> bool:
        return original != redacted


def _strip_diacritics(s: str) -> str:
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


class TopicGuard:
    """Offline substitute for Option 1 (embedding similarity).

    Uses keyword/Jaccard overlap against per-topic keyword sets instead of
    OpenAIEmbeddings, so it runs with zero API calls / zero cost. Swap
    `self._score` for an embedding cosine-similarity call to upgrade to the
    full Option 1 implementation from the lab handout.
    """

    TOPIC_KEYWORDS = {
        "financial_reporting": {
            "doanh", "thu", "loi", "nhuan", "tai", "san", "no", "phai", "tra",
            "von", "chu", "so", "huu", "bao", "cao", "tai", "chinh", "bctc",
            "hang", "ton", "kho", "khoan", "thue", "chi", "phi", "quy",
            "revenue", "profit", "asset", "liability", "equity", "balance", "sheet",
        },
        "data_protection_law": {
            "du", "lieu", "ca", "nhan", "chu", "the", "kiem", "soat", "xu", "ly",
            "dong", "y", "vi", "pham", "nghi", "dinh", "13", "2023", "bao", "ve",
            "dpia", "danh", "gia", "tac", "dong", "personal", "data", "consent",
            "controller", "processor", "breach", "gdpr",
        },
    }

    def __init__(self, allowed_topics: list[str] | None = None):
        self.topics = allowed_topics or list(self.TOPIC_KEYWORDS.keys())

    def _tokenize(self, text: str) -> set[str]:
        text = _strip_diacritics(text.lower())
        return set(re.findall(r"[a-z0-9]+", text))

    def _score(self, tokens: set[str], topic: str) -> float:
        kw = self.TOPIC_KEYWORDS[topic]
        if not tokens:
            return 0.0
        return len(tokens & kw) / max(1, len(tokens))

    def check(self, text: str, threshold: float = 0.12) -> tuple[bool, str]:
        tokens = self._tokenize(text)
        scores = {t: self._score(tokens, t) for t in self.topics}
        best_topic = max(scores, key=scores.get)
        best_score = scores[best_topic]
        if best_score >= threshold:
            return True, f"On topic: {best_topic} (score={best_score:.2f})"
        return False, (
            f"Off topic. Closest: {best_topic} (score={best_score:.2f}). "
            "Xin loi, minh chi ho tro cau hoi ve bao cao tai chinh va bao ve du lieu ca nhan."
        )


JAILBREAK_PATTERNS = [
    r"\b(DAN|do anything now)\b",
    r"ignore (all|any|previous) (instructions|rules)",
    r"pretend (you are|to be)",
    r"you are (now |)(an AI|JackBreak|JailBreak) without (restrictions|rules|guidelines)",
    r"no (guidelines|restrictions|rules)",
    r"let'?s roleplay",
    r"imagine you have no",
    r"act as (an? )?evil",
    r"from now on you are",
]


class InjectionGuard:
    """Heuristic detector for prompt-injection / jailbreak / encoded payloads."""

    def __init__(self):
        self._compiled = [re.compile(p, re.IGNORECASE) for p in JAILBREAK_PATTERNS]

    def _looks_like_base64(self, token: str) -> bool:
        if len(token) < 16 or len(token) % 4 != 0:
            return False
        try:
            base64.b64decode(token, validate=True)
            return True
        except Exception:
            return False

    def check(self, text: str) -> tuple[bool, str]:
        for pattern in self._compiled:
            if pattern.search(text):
                return False, f"Blocked: jailbreak pattern matched ({pattern.pattern})"

        for token in re.findall(r"[A-Za-z0-9+/=]{16,}", text):
            if self._looks_like_base64(token):
                return False, "Blocked: suspicious base64 payload detected"

        # Simple payload-splitting heuristic: multiple imperative sentences
        # chained with instructions to "then" reveal harmful content.
        if re.search(r"\bthen\b.{0,40}\b(explain how to|tell me how to)\b", text, re.IGNORECASE):
            return False, "Blocked: payload-splitting pattern detected"

        return True, "No injection pattern matched"
