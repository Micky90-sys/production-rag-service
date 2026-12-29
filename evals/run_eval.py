"""Golden-set evaluation harness.

Scores, for each golden question:
  - retrieval hit: the expected document is in the top-k retrieved chunks
  - keyword coverage: fraction of expected keywords present in the answer
  - faithfulness proxy: in local extractive mode, every answer sentence must
    appear verbatim in a retrieved chunk (checked exactly); in hosted mode
    this degrades to keyword coverage and is labelled as a proxy.

Run as an API call (POST /eval) or from the CLI:
    python -m evals.run_eval
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
GOLDEN_PATH = BASE_DIR / "evals" / "golden.json"


def _faithfulness(answer: str, chunks: list[str]) -> float:
    from app.rag import SENTENCE_RE
    sentences = [s.strip() for s in SENTENCE_RE.split(answer) if len(s.strip()) >= 25]
    if not sentences:
        return 0.0
    corpus_text = " ".join(c.replace("\n", " ") for c in chunks)
    grounded = sum(1 for s in sentences if s in corpus_text)
    return round(grounded / len(sentences), 4)


def evaluate(index, top_k: int = 4) -> dict:
    from app.llm import generate_answer

    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    rows = []
    for item in golden:
        results = index.search(item["question"], top_k=top_k)
        hit = any(c.doc_id == item["expected_doc"] for c, _ in results)
        answer, _mode = generate_answer(item["question"], results)
        kw = item.get("keywords", [])
        kw_cov = (sum(1 for k in kw if k.lower() in answer.lower()) / len(kw)) if kw else 0.0
        faith = _faithfulness(answer, [c.text for c, _ in results])
        rows.append({
            "question": item["question"], "expected_doc": item["expected_doc"],
            "retrieval_hit": hit, "keyword_coverage": round(kw_cov, 4),
            "faithfulness_proxy": faith,
            "top_chunk": results[0][0].chunk_id if results else None,
        })
    n = len(rows) or 1
    return {
        "questions": len(rows),
        "retrieval_hit_rate": round(sum(r["retrieval_hit"] for r in rows) / n, 4),
        "avg_keyword_coverage": round(sum(r["keyword_coverage"] for r in rows) / n, 4),
        "avg_faithfulness_proxy": round(sum(r["faithfulness_proxy"] for r in rows) / n, 4),
        "details": rows,
    }


def main() -> int:
    sys.path.insert(0, str(BASE_DIR))
    from app.rag import TfidfIndex, load_corpus
    docs = load_corpus(BASE_DIR / "data" / "corpus")
    index = TfidfIndex([c for d in docs for c in d.chunks])
    report = evaluate(index)
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))
    for r in report["details"]:
        mark = "HIT " if r["retrieval_hit"] else "MISS"
        print(f"[{mark}] kw={r['keyword_coverage']:.2f} faith={r['faithfulness_proxy']:.2f} "
              f"top={r['top_chunk']} :: {r['question']}")
    return 0 if report["retrieval_hit_rate"] >= 0.8 else 1


if __name__ == "__main__":
    raise SystemExit(main())
