"""Core RAG engine: chunking, TF-IDF retrieval, extractive answering.

No paid API key is required. Retrieval uses a deterministic TF-IDF index
built with the Python standard library only. Answering is extractive by
default: the answer is composed of the most relevant sentences from the
retrieved chunks, so every sentence is traceable to a cited source.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

TOKEN_RE = re.compile(r"[a-z0-9]+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "how", "what", "when", "where", "which", "who",
    "can", "could", "should", "would", "will", "shall", "may", "might",
    "of", "in", "on", "at", "to", "for", "with", "by", "from", "and",
    "or", "but", "if", "then", "than", "as", "it", "its", "this", "that",
    "these", "those", "i", "you", "we", "they", "he", "she", "my", "your",
}


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


@dataclass
class Chunk:
    chunk_id: str          # e.g. "webhook-handling#2"
    doc_id: str            # e.g. "webhook-handling"
    title: str
    text: str
    index: int


@dataclass
class Document:
    doc_id: str
    title: str
    text: str
    chunks: list[Chunk] = field(default_factory=list)


def chunk_text(text: str, max_chars: int = 700, overlap_chars: int = 120) -> list[str]:
    """Split text into paragraph-aware chunks with a small overlap."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            if len(para) <= max_chars:
                current = para
            else:  # very long paragraph: hard-split with overlap
                start = 0
                pieces = []
                while start < len(para):
                    pieces.append(para[start:start + max_chars])
                    start += max_chars - overlap_chars
                chunks.extend(pieces[:-1])
                current = pieces[-1]
    if current:
        chunks.append(current)
    return chunks


def load_corpus(corpus_dir: Path) -> list[Document]:
    docs: list[Document] = []
    for path in sorted(corpus_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        lines = raw.splitlines()
        title = path.stem.replace("-", " ").title()
        body = raw
        if lines and lines[0].startswith("# "):
            title = lines[0][2:].strip()
            body = "\n".join(lines[1:]).strip()
        doc = Document(doc_id=path.stem, title=title, text=body)
        for i, piece in enumerate(chunk_text(body)):
            doc.chunks.append(Chunk(
                chunk_id=f"{path.stem}#{i}", doc_id=path.stem,
                title=title, text=piece, index=i,
            ))
        docs.append(doc)
    return docs


class TfidfIndex:
    """Deterministic TF-IDF cosine index over chunks (stdlib only)."""

    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self._idf: dict[str, float] = {}
        self._vectors: list[dict[str, float]] = []
        self._build()

    def _build(self) -> None:
        n = len(self.chunks)
        df: Counter[str] = Counter()
        tokenized = []
        for chunk in self.chunks:
            toks = tokenize(chunk.text)
            tokenized.append(toks)
            df.update(set(toks))
        self._idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
        for toks in tokenized:
            self._vectors.append(self._vectorize(toks))

    def _vectorize(self, toks: list[str]) -> dict[str, float]:
        if not toks:
            return {}
        counts = Counter(toks)
        vec = {t: (c / len(toks)) * self._idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def search(self, query: str, top_k: int = 4) -> list[tuple[Chunk, float]]:
        qvec = self._vectorize(tokenize(query))
        if not qvec:
            return []
        scored = []
        for chunk, vec in zip(self.chunks, self._vectors):
            score = sum(qvec.get(t, 0.0) * v for t, v in vec.items())
            if score > 0:
                scored.append((chunk, round(score, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


def extractive_answer(query: str, results: list[tuple[Chunk, float]],
                      max_sentences: int = 3) -> str:
    """Compose an answer from the top sentences of the retrieved chunks.

    Every sentence in the answer comes verbatim from a retrieved chunk,
    which is what makes the faithfulness check in the eval harness possible.
    """
    if not results:
        return "I don't have enough information in the knowledge base to answer that."
    qtoks = set(tokenize(query))
    candidates: list[tuple[float, str]] = []
    seen: set[str] = set()
    for chunk, chunk_score in results:
        for sent in SENTENCE_RE.split(chunk.text.replace("\n", " ")):
            sent = sent.strip()
            if len(sent) < 25 or sent.lower() in seen:
                continue
            seen.add(sent.lower())
            overlap = len(qtoks & set(tokenize(sent)))
            candidates.append((chunk_score + 0.05 * overlap, sent))
    candidates.sort(key=lambda x: x[0], reverse=True)
    chosen = [s for _, s in candidates[:max_sentences]]
    return " ".join(chosen) if chosen else results[0][0].text[:300]
