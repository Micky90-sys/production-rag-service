"""Usage & cost tracking.

Every query is logged with an estimated token count and cost so a client
can see exactly what the service costs to run. In local mode the LLM cost
is 0 — the estimate shows what the same traffic *would* cost in the
optional hosted-LLM mode, using a configurable price.
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field


def estimate_tokens(text: str) -> int:
    """Cheap, deterministic token estimate (~4 chars per token)."""
    return max(1, round(len(text) / 4))


@dataclass
class UsageEntry:
    timestamp: float
    question: str
    prompt_tokens: int
    completion_tokens: int
    mode: str
    estimated_cost_usd: float


@dataclass
class UsageLog:
    # Price used only to *estimate* hosted-mode cost: USD per 1M tokens.
    price_per_million_tokens: float = field(
        default_factory=lambda: float(os.getenv("LLM_PRICE_PER_M_TOKENS", "5.0")))
    entries: list[UsageEntry] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def record(self, question: str, context: str, answer: str, mode: str) -> UsageEntry:
        prompt_tokens = estimate_tokens(question + context)
        completion_tokens = estimate_tokens(answer)
        total = prompt_tokens + completion_tokens
        cost = round(total / 1_000_000 * self.price_per_million_tokens, 6)
        entry = UsageEntry(time.time(), question, prompt_tokens,
                           completion_tokens, mode, cost)
        with self._lock:
            self.entries.append(entry)
        return entry

    def summary(self) -> dict:
        with self._lock:
            entries = list(self.entries)
        total_tokens = sum(e.prompt_tokens + e.completion_tokens for e in entries)
        total_cost = round(sum(e.estimated_cost_usd for e in entries), 6)
        return {
            "queries": len(entries),
            "total_tokens_estimated": total_tokens,
            "total_estimated_cost_usd": total_cost,
            "avg_cost_per_query_usd": round(total_cost / len(entries), 6) if entries else 0.0,
            "price_per_million_tokens_usd": self.price_per_million_tokens,
            "note": "Local mode runs at $0 LLM cost; cost figures estimate hosted-LLM pricing.",
            "recent": [
                {"question": e.question, "tokens": e.prompt_tokens + e.completion_tokens,
                 "estimated_cost_usd": e.estimated_cost_usd, "mode": e.mode}
                for e in entries[-10:]
            ],
        }
