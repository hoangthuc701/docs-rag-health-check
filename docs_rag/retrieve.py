"""Find the chunks most likely to answer a question.

v0 is BM25 only (rank_bm25 over lowercase word tokens). Everything is in
memory: 682 chunks need no vector database.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from .ingest import Chunk, load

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


class Retriever:
    def __init__(self, chunks: list[Chunk] | None = None):
        self.chunks = chunks if chunks is not None else load()
        self.by_id = {c.id: c for c in self.chunks}
        self.bm25 = BM25Okapi([tokenize(c.text) for c in self.chunks])

    def search(self, question: str, k: int = 5) -> list[Hit]:
        scores = self.bm25.get_scores(tokenize(question))
        order = sorted(range(len(self.chunks)), key=lambda i: -scores[i])[:k]
        return [Hit(self.chunks[i], float(scores[i]), r + 1) for r, i in enumerate(order)]
