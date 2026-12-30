"""Answer generation: local extractive mode by default, optional OpenAI mode.

Set LLM_MODE=openai and OPENAI_API_KEY to use a hosted model. The service
never requires it: without those variables it runs fully offline.
"""
from __future__ import annotations

import logging
import os

from .rag import Chunk, extractive_answer

logger = logging.getLogger(__name__)


def generate_answer(query: str, results: list[tuple[Chunk, float]]) -> tuple[str, str]:
    """Return (answer, mode). Falls back to local mode on any hosted failure."""
    mode = os.getenv("LLM_MODE", "local").lower()
    api_key = os.getenv("OPENAI_API_KEY", "")
    if mode == "openai" and api_key and results:
        try:
            return _openai_answer(query, results, api_key), "openai"
        except Exception as exc:  # noqa: BLE001 - deliberate: never let the
            # optional hosted mode break the service; fall back to local mode
            logger.warning("Hosted LLM call failed (%s); using local mode", exc)
    return extractive_answer(query, results), "local-extractive"


def _openai_answer(query: str, results: list[tuple[Chunk, float]], api_key: str) -> str:
    import httpx  # local import: only needed in hosted mode

    context = "\n\n".join(
        f"[{c.chunk_id}] {c.text}" for c, _ in results)
    payload = {
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content":
             "Answer only from the provided context. Cite chunk ids like [doc#0]. "
             "If the context does not contain the answer, say so."},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"},
        ],
        "temperature": 0,
    }
    resp = httpx.post("https://api.openai.com/v1/chat/completions",
                      headers={"Authorization": f"Bearer {api_key}"},
                      json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()
