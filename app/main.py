"""FastAPI service for the production-RAG demo.

Endpoints:
  GET  /health     liveness + index stats
  GET  /documents  ingested documents and chunk counts
  POST /ingest     (re)build the index from the corpus on disk
  POST /query      answer a question with citations; logs usage/cost
  GET  /usage      cost / usage dashboard (JSON)
  POST /eval       run the golden-set evaluation and return scores
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .cost import UsageLog
from .llm import generate_answer
from .rag import Document, TfidfIndex, load_corpus

BASE_DIR = Path(__file__).resolve().parent.parent
CORPUS_DIR = Path(os.getenv("CORPUS_DIR", BASE_DIR / "data" / "corpus"))
GOLDEN_PATH = BASE_DIR / "evals" / "golden.json"

from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    build_index()
    yield


app = FastAPI(title="Fintech RAG Service (demo)", version="0.1.0", lifespan=lifespan)

state: dict = {"docs": [], "index": None}
usage = UsageLog()


def build_index() -> int:
    docs: list[Document] = load_corpus(CORPUS_DIR)
    chunks = [c for d in docs for c in d.chunks]
    state["docs"] = docs
    state["index"] = TfidfIndex(chunks)
    return len(chunks)


class QueryRequest(BaseModel):
    question: str = Field(min_length=3)
    top_k: int = Field(default=4, ge=1, le=10)


@app.get("/health")
def health() -> dict:
    idx: TfidfIndex | None = state["index"]
    return {"status": "ok", "documents": len(state["docs"]),
            "chunks": len(idx.chunks) if idx else 0,
            "llm_mode": os.getenv("LLM_MODE", "local")}


@app.get("/documents")
def documents() -> dict:
    return {"documents": [
        {"doc_id": d.doc_id, "title": d.title, "chunks": len(d.chunks)}
        for d in state["docs"]]}


@app.post("/ingest")
def ingest() -> dict:
    n = build_index()
    return {"ingested_documents": len(state["docs"]), "chunks": n}


@app.post("/query")
def query(req: QueryRequest) -> dict:
    idx: TfidfIndex = state["index"]
    results = idx.search(req.question, top_k=req.top_k)
    answer, mode = generate_answer(req.question, results)
    context = "\n".join(c.text for c, _ in results)
    entry = usage.record(req.question, context, answer, mode)
    return {
        "question": req.question,
        "answer": answer,
        "mode": mode,
        "citations": [
            {"doc_id": c.doc_id, "chunk_id": c.chunk_id, "title": c.title,
             "score": score, "snippet": c.text[:240]}
            for c, score in results
        ],
        "usage": {"tokens_estimated": entry.prompt_tokens + entry.completion_tokens,
                  "estimated_cost_usd": entry.estimated_cost_usd},
    }


@app.get("/usage")
def usage_summary() -> dict:
    return usage.summary()


@app.post("/eval")
def run_eval() -> dict:
    from evals.run_eval import evaluate  # local import avoids a cycle
    return evaluate(state["index"])
