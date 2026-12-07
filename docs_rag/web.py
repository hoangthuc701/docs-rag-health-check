"""Minimal web UI: ask a question, read the answer, click a citation to see the source.

    python -m docs_rag serve            # http://127.0.0.1:8000

Same pipeline and settings as the measured test run (hybrid retrieval, 8 sections).
Each cited section links to its lines in the .rst file at the pinned docs commit.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .answer import answer
from .providers import Settings
from .retrieve import Retriever

K = 8  # sections per question, as in the test run
DOCS_COMMIT = "622c02c0ed967aaecfcf136cbe71e579bd322bf2"  # same as scripts/fetch_odoo_docs.py
SOURCE_URL = "https://github.com/odoo/documentation/blob/{commit}/content/applications/finance/{doc}.rst#L{start}-L{end}"
PAGE = Path(__file__).with_name("web_page.html")

app = FastAPI(title="Odoo Accounting docs assistant")


@lru_cache(maxsize=1)
def retriever() -> Retriever:
    # loading BM25 + embeddings takes a few seconds, so do it once
    return Retriever(mode="hybrid")


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@app.post("/api/ask")
def ask(body: Ask) -> dict:
    s = Settings.from_env()
    if not s.api_key:
        raise HTTPException(503, "No LLM_API_KEY set in .env")
    hits = retriever().search(body.question.strip(), K)
    try:
        ans = answer(s, body.question.strip(), hits)
    except Exception as e:  # provider down, bad key, timeout: show it, don't crash the page
        raise HTTPException(502, f"Model call failed: {type(e).__name__}") from e
    return {
        "text": ans.text,
        "refused": ans.refused,
        # every retrieved section, numbered as in the answer; the page shows the cited ones
        "sections": [{
            "n": h.rank,
            "cited": h.chunk.id in ans.cited_ids,
            "title": " > ".join(h.chunk.path),
            "text": h.chunk.text,
            "url": SOURCE_URL.format(commit=DOCS_COMMIT, doc=h.chunk.doc,
                                     start=h.chunk.start, end=h.chunk.end),
        } for h in hits],
        "latency_s": ans.latency_s,
        "tokens": [ans.input_tokens, ans.output_tokens],
        "cost_usd": s.cost(ans.input_tokens, ans.output_tokens),
        "model": ans.model,
    }
