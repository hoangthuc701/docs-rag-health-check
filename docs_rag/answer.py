"""Answer a question from retrieved chunks only, with [n] citations.

The model sees the top-k chunks numbered [1]..[k]. It must cite every claim and
reply with REFUSAL (exactly) when the chunks do not support an answer, so a
refusal can be detected without another model call.
"""
from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass, field

from .providers import Settings, complete
from .retrieve import Hit

PROMPT_VERSION = "v0"
REFUSAL = "I could not find this in the documentation."

SYSTEM = f"""You answer questions about Odoo Accounting using ONLY the numbered documentation excerpts provided.
Rules:
- Every sentence that states a fact ends with the excerpt number(s) it comes from, like [2] or [1][3].
- Do not use knowledge from outside the excerpts.
- If the excerpts do not contain the answer, reply with exactly: {REFUSAL}
- Be brief: at most 4 sentences or a short numbered list of steps."""


def build_prompt(question: str, hits: list[Hit]) -> str:
    parts = []
    for h in hits:
        parts.append(f"[{h.rank}] ({h.chunk.id})\n{h.chunk.text}")
    return "Documentation excerpts:\n\n" + "\n\n---\n\n".join(parts) + f"\n\nQuestion: {question}"


@dataclass
class Answer:
    text: str
    refused: bool
    cited_ids: list[str]  # chunk ids, in order of first citation
    retrieved_ids: list[str]
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    model: str = ""
    prompt_version: str = PROMPT_VERSION
    bad_citations: list[int] = field(default_factory=list)  # [n] outside 1..k

    def to_dict(self) -> dict:
        return asdict(self)


def is_refusal(text: str) -> bool:
    """A refusal states the fixed line and cites nothing. A cited answer that also says
    'the docs don't cover the rest' is a (partial) answer, not a refusal."""
    return REFUSAL.lower().rstrip(".") in text.lower() and not re.search(r"\[\d+\]", text)


def parse(text: str, hits: list[Hit]) -> tuple[bool, list[str], list[int]]:
    refused = is_refusal(text)
    cited, bad = [], []
    for n in (int(x) for x in re.findall(r"\[(\d+)\]", text)):
        if 1 <= n <= len(hits):
            cid = hits[n - 1].chunk.id
            if cid not in cited:
                cited.append(cid)
        elif n not in bad:
            bad.append(n)
    return refused, cited, bad


def answer(s: Settings, question: str, hits: list[Hit]) -> Answer:
    t0 = time.perf_counter()
    reply = complete(s, SYSTEM, build_prompt(question, hits))
    latency = time.perf_counter() - t0
    refused, cited, bad = parse(reply.text, hits)
    return Answer(reply.text.strip(), refused, cited, [h.chunk.id for h in hits],
                  reply.input_tokens, reply.output_tokens, round(latency, 3), s.model,
                  bad_citations=bad)
