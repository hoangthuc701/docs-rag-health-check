"""Find the chunks most likely to answer a question.

Three modes, chosen with RETRIEVAL in .env or the --retrieval flag:
- bm25: keyword match (rank_bm25 over lowercase word tokens). v0.
- dense: cosine similarity of local embeddings (fastembed, bge-small-en-v1.5).
- hybrid: both rankings merged with reciprocal rank fusion (RRF).

Everything is in memory: 682 chunks need no vector database. Chunk vectors are
cached in var/ and rebuilt when the chunk list changes.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from .ingest import Chunk, load

ROOT = Path(__file__).resolve().parent.parent
VAR = ROOT / "var"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
RRF_K = 60  # standard constant; damps the weight of the very top ranks

STOP = set("""a an and are as at be by can do does for from how i if in into is it its me my of on or
so that the their then there these this to was we what when where which who why will with you your
odoo""".split())


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


@dataclass
class Hit:
    chunk: Chunk
    score: float
    rank: int  # 1-based


class Embedder:
    """Local embedding model; downloads once into var/models."""

    def __init__(self):
        from fastembed import TextEmbedding  # optional dependency, only for dense/hybrid
        self.model = TextEmbedding(EMBED_MODEL, cache_dir=str(VAR / "models"))

    def docs(self, texts: list[str]) -> np.ndarray:
        return self._norm(np.array(list(self.model.passage_embed(texts))))

    def query(self, text: str) -> np.ndarray:
        return self._norm(np.array(list(self.model.query_embed([text]))))[0]

    @staticmethod
    def _norm(m: np.ndarray) -> np.ndarray:
        return m / np.linalg.norm(m, axis=-1, keepdims=True)


class Retriever:
    @staticmethod
    def default_mode() -> str:
        return os.getenv("RETRIEVAL", "hybrid")

    def __init__(self, chunks: list[Chunk] | None = None, mode: str | None = None):
        self.mode = mode or self.default_mode()
        if self.mode not in ("bm25", "dense", "hybrid"):
            raise ValueError(f"unknown retrieval mode {self.mode!r}")
        self.chunks = chunks if chunks is not None else load()
        self.by_id = {c.id: c for c in self.chunks}
        self.bm25 = BM25Okapi([tokenize(c.text) for c in self.chunks])
        self.embedder = self.vectors = None
        if self.mode != "bm25":
            self.embedder = Embedder()
            self.vectors = self._load_vectors()

    def _load_vectors(self) -> np.ndarray:
        key = hashlib.sha1((EMBED_MODEL + "".join(c.id + c.text for c in self.chunks)).encode()).hexdigest()[:12]
        path = VAR / f"vectors-{key}.npy"
        if path.exists():
            return np.load(path)
        vecs = self.embedder.docs([c.text for c in self.chunks])
        VAR.mkdir(exist_ok=True)
        np.save(path, vecs)
        return vecs

    def _bm25_scores(self, question: str) -> np.ndarray:
        return np.asarray(self.bm25.get_scores(tokenize(question)))

    def _dense_scores(self, question: str) -> np.ndarray:
        return self.vectors @ self.embedder.query(question)

    def search(self, question: str, k: int = 5) -> list[Hit]:
        if self.mode == "bm25":
            scores = self._bm25_scores(question)
        elif self.mode == "dense":
            scores = self._dense_scores(question)
        else:
            scores = np.zeros(len(self.chunks))
            for s in (self._bm25_scores(question), self._dense_scores(question)):
                ranks = np.empty(len(s), dtype=int)
                ranks[np.argsort(-s, kind="stable")] = np.arange(1, len(s) + 1)
                scores += 1.0 / (RRF_K + ranks)
        order = np.argsort(-scores, kind="stable")[:k]
        return [Hit(self.chunks[i], float(scores[i]), r + 1) for r, i in enumerate(order)]
