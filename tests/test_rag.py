import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.cost import UsageLog, estimate_tokens
from app.main import app
from app.rag import TfidfIndex, chunk_text, load_corpus

BASE = Path(__file__).resolve().parent.parent


def _index():
    docs = load_corpus(BASE / "data" / "corpus")
    return docs, TfidfIndex([c for d in docs for c in d.chunks])


def test_corpus_loads_and_chunks():
    docs, _ = _index()
    assert len(docs) == 5
    for d in docs:
        assert len(d.chunks) >= 1
        for c in d.chunks:
            assert c.chunk_id.startswith(d.doc_id + "#")
            assert len(c.text) > 50


def test_chunking_respects_max_chars_for_paragraphs():
    text = "\n\n".join(["word " * 60] * 6)
    chunks = chunk_text(text, max_chars=400)
    assert len(chunks) >= 2


def test_retrieval_finds_refund_doc():
    _, idx = _index()
    results = idx.search("How long does a card refund take?", top_k=3)
    assert results
    assert results[0][0].doc_id == "refund-policy"


def test_retrieval_finds_webhook_doc():
    _, idx = _index()
    results = idx.search("verify webhook signature signing secret", top_k=3)
    assert results[0][0].doc_id == "webhook-handling"


def test_empty_query_returns_nothing():
    _, idx = _index()
    assert idx.search("the and of", top_k=3) == []


def test_query_endpoint_returns_citations():
    with TestClient(app) as client:
        r = client.post("/query", json={"question": "How long is an idempotency key valid?"})
        assert r.status_code == 200
        body = r.json()
        assert body["citations"], "expected citations"
        assert body["citations"][0]["doc_id"] == "idempotency-and-payouts"
        assert "chunk_id" in body["citations"][0]
        assert "24 hours" in body["answer"]


def test_health_and_documents_endpoints():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        docs = client.get("/documents").json()["documents"]
        assert len(docs) == 5


def test_usage_log_records_cost():
    log = UsageLog(price_per_million_tokens=5.0)
    e = log.record("question?", "some context", "some answer", "local-extractive")
    assert e.prompt_tokens > 0 and e.estimated_cost_usd > 0
    s = log.summary()
    assert s["queries"] == 1 and s["total_tokens_estimated"] > 0


def test_estimate_tokens_positive():
    assert estimate_tokens("abcd") >= 1
    assert estimate_tokens("a" * 400) == 100


def test_eval_harness_hit_rate():
    from evals.run_eval import evaluate
    _, idx = _index()
    report = evaluate(idx)
    assert report["questions"] == 10
    assert report["retrieval_hit_rate"] >= 0.8, report
    assert report["avg_faithfulness_proxy"] >= 0.8, report
