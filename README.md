# Fintech RAG Service — Production-Style Demo

[![CI](https://github.com/Micky90-sys/production-rag-service/actions/workflows/ci.yml/badge.svg)](https://github.com/Micky90-sys/production-rag-service/actions/workflows/ci.yml)

**Watch the walkthrough (2:44)** — the code, the eval numbers and the quality gates behind this project.

[![Walkthrough video](https://img.youtube.com/vi/yTuwQ2wYHQs/hqdefault.jpg)](https://www.youtube.com/watch?v=yTuwQ2wYHQs)

A retrieval-augmented generation (RAG) service over a payments knowledge base,
built the way a production engagement would be: **cited answers, a measured
evaluation harness, and per-query cost tracking** — not just a chat box over
some documents.

It runs **fully offline with no API key and $0 LLM cost** by default, so you can
clone it and verify every claim in this README yourself in under two minutes.

## The problem it solves

Support and operations teams in fintech / B2B SaaS answer the same policy
questions repeatedly (refunds, webhooks, reconciliation, disputes, payouts),
and generic chatbots answer them with confident, unsourced text. This service
answers **only from your documents**, shows **which document and chunk** each
answer came from, **measures** answer quality on a golden question set, and
**logs the cost of every query**.

## Architecture

```mermaid
flowchart LR
    D[Corpus: Markdown docs] -->|ingest + chunk| I[TF-IDF index<br/>stdlib, deterministic]
    Q[POST /query] --> I
    I -->|top-k chunks + scores| A[Answer generator]
    A -->|local: extractive<br/>optional: OpenAI| R[Answer + citations]
    Q --> U[Usage log<br/>tokens + cost per query]
    E[Golden Q&A set] -->|POST /eval or CLI| H[Eval harness<br/>hit-rate / keywords / faithfulness]
    H --> I
```

Design choices, and why:

- **Deterministic TF-IDF retrieval (Python stdlib only)** in the default mode:
  no embedding API, no vector database to run, results are reproducible —
  the same question always returns the same chunks and scores. In production
  this layer is swapped for embeddings + pgvector/Qdrant behind the same
  `search()` interface.
- **Extractive answering by default**: answer sentences are taken verbatim
  from retrieved chunks. That is what makes faithfulness *checkable* instead
  of a matter of opinion (see eval results below).
- **Optional hosted mode**: set `LLM_MODE=openai` and `OPENAI_API_KEY` and the
  same retrieved context is sent to a hosted model with a "cite your chunks,
  answer only from context" system prompt. It is an enhancement, never a
  requirement, and any hosted failure falls back to local mode.
- **Cost is a first-class endpoint** (`GET /usage`), because "what will this
  cost me per month?" is the first question a real client asks.

## Run it (3 commands)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Corpus on disk at startup: **5 documents, 15 chunks** (refund policy, webhook
handling, reconciliation, disputes & chargebacks, idempotency & payouts —
sample documents written for this demo, no real company data).

## Demo

```bash
curl -s localhost:8000/health
# {"status":"ok","documents":5,"chunks":15,"llm_mode":"local"}

curl -s -X POST localhost:8000/query -H 'Content-Type: application/json' \
  -d '{"question":"How long does a card refund take to appear on a statement?"}'
```

Real output captured from a local run:

```json
{
  "question": "How long does a card refund take to appear on a statement?",
  "answer": "The time a refund takes to appear on a customer's statement depends on the payment method. Card refunds typically take 5 to 10 business days after approval. Bank debit refunds can take up to 10 business days.",
  "mode": "local-extractive",
  "citations": [
    {"doc_id": "refund-policy", "chunk_id": "refund-policy#1", "title": "Refund Policy", "score": 0.3412, "snippet": "The time a refund takes to appear on a customer's statement depends on the payment method. Card refunds typically take 5 to 10 business days after approval..."},
    {"doc_id": "refund-policy", "chunk_id": "refund-policy#2", "title": "Refund Policy", "score": 0.1834, "snippet": "Refund fees are not returned..."},
    {"doc_id": "refund-policy", "chunk_id": "refund-policy#0", "title": "Refund Policy", "score": 0.1781, "snippet": "A customer can request a refund within 30 calendar days..."}
  ],
  "usage": {"tokens_estimated": 576, "estimated_cost_usd": 0.00288}
}
```

Cost dashboard after 2 queries (`GET /usage`, real run):

```json
{"queries": 2, "total_tokens_estimated": 1247,
 "total_estimated_cost_usd": 0.006235, "avg_cost_per_query_usd": 0.003118,
 "price_per_million_tokens_usd": 5.0,
 "note": "Local mode runs at $0 LLM cost; cost figures estimate hosted-LLM pricing."}
```

## Evaluation

Golden set: 10 questions (`evals/golden.json`), each with an expected source
document and expected keywords. Run it via `POST /eval` or:

```bash
python -m evals.run_eval
```

Results from the actual run (local mode):

| Metric | Score | Meaning |
|---|---|---|
| Retrieval hit-rate | **1.00** (10/10) | Expected document in the top-4 retrieved chunks |
| Avg keyword coverage | **0.90** | Expected keywords present in the answer |
| Avg faithfulness proxy | **1.00** | Every answer sentence appears verbatim in a retrieved chunk (exact check in extractive mode) |

One honest miss: for *"Can a refund be sent to a different card?"* the correct
document and chunk are retrieved (hit), but the extractive answer's top
sentences did not include the expected keyword phrase — keyword coverage 0.00
on that single question. That is exactly the kind of failure the harness
exists to surface before a client does.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
# 10 passed
```

The suite covers corpus ingestion/chunking, retrieval correctness,
citation shape, the query/health/documents endpoints, usage/cost accounting,
and an end-to-end eval gate (hit-rate and faithfulness must stay ≥ 0.8).

## Project layout

```
app/
  main.py    FastAPI endpoints: /health /documents /ingest /query /usage /eval
  rag.py     chunking, TF-IDF index, extractive answering (stdlib only)
  llm.py     local mode + optional OpenAI mode with fallback
  cost.py    per-query token/cost log and summary
data/corpus/ 5 sample payments documents (Markdown)
evals/       golden.json (10 Q&A) + run_eval.py (API + CLI)
tests/       pytest suite (10 tests)
```

## What production hardening comes next

- Swap TF-IDF for embeddings + a vector store (pgvector/Qdrant) with hybrid
  BM25 + vector retrieval and a re-ranker
- Persist usage logs (Postgres) and add per-tenant cost budgets and alerts
- AuthN/AuthZ, rate limiting, and request tracing (OpenTelemetry)
- Larger, client-owned golden sets in CI, with regression gates on deploys
- PII redaction before any hosted-LLM call; data-residency controls
- Async ingestion pipeline for large corpora with document versioning

## Scope / first engagement

This pattern is offered as a fixed-scope first ticket: your documents, a
working cited-answer service, an eval harness on your questions, and a cost
report — before any larger build is discussed.

---

Sample corpus and code written for demonstration. No real company data,
no third-party text.
