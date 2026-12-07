"""Deterministic scores: no model is needed to compute any number in this file.

Question kinds (see data/questions/*.jsonl):
- single: one gold chunk holds the answer
- multi: two gold chunks, both needed
- unanswerable: the docs do not answer it; the right reply is a refusal

`also_ok` lists other chunks that state the same fact; retrieving or citing them
counts the same as the gold chunk.
"""
from __future__ import annotations

from dataclasses import dataclass


def allowed(q: dict) -> set[str]:
    return set(q.get("gold_ids", [])) | set(q.get("also_ok", []))


def retrieval_recall(q: dict, retrieved: list[str], k: int = 5) -> float | None:
    """Share of needed gold chunks found in the top k. None for unanswerable questions."""
    if q["kind"] == "unanswerable":
        return None
    top = set(retrieved[:k])
    gold = q["gold_ids"]
    covered = sum(g in top for g in gold)
    if covered < len(gold):  # an also_ok chunk can stand in for a missing gold chunk
        covered += min(len(gold) - covered, sum(a in top for a in q.get("also_ok", [])))
    return covered / len(gold)


@dataclass
class Outcome:
    qid: str
    kind: str
    recall: float | None
    refused: bool | None = None  # None when only retrieval ran
    cited: int = 0  # number of distinct chunks cited
    cited_ok: int = 0  # of those, how many are gold / also_ok
    correct: str | None = None  # judge or human verdict: correct | partial | wrong
    unsupported: bool | None = None  # judge: a claim not backed by the excerpt it cites

    @property
    def answerable(self) -> bool:
        return self.kind != "unanswerable"

    def failures(self) -> list[str]:
        """Automatic failure labels; the manual taxonomy in the report builds on these."""
        out = []
        if self.answerable and self.recall is not None and self.recall < 1:
            out.append("retrieval_miss")
        if self.refused is None:
            return out
        if self.answerable and self.refused:
            out.append("wrong_refusal")
        if not self.answerable and not self.refused:
            out.append("no_refusal")
        if self.answerable and not self.refused:
            if self.cited == 0:
                out.append("no_citation")
            elif self.cited_ok < self.cited:
                out.append("citation_off_gold")
        if self.correct in ("wrong", "partial"):
            out.append(f"answer_{self.correct}")
        if self.unsupported:
            out.append("unsupported_claim")
        return out


def score(q: dict, retrieved: list[str], ans: dict | None, k: int = 5) -> Outcome:
    o = Outcome(q["id"], q["kind"], retrieval_recall(q, retrieved, k))
    if ans is not None:
        o.refused = bool(ans["refused"])
        ok = allowed(q)
        o.cited = len(ans["cited_ids"])
        o.cited_ok = sum(c in ok for c in ans["cited_ids"])
    return o


def pct(n: float, d: float) -> str:
    return f"{100 * n / d:.1f}%" if d else "—"


def summarize(outs: list[Outcome], k: int = 5) -> dict[str, str]:
    """One row of the results table."""
    ans = [o for o in outs if o.answerable]
    una = [o for o in outs if not o.answerable]
    rows = {
        "questions": f"{len(outs)} ({len(ans)} answerable, {len(una)} unanswerable)",
        f"recall@{k}": pct(sum(o.recall for o in ans), len(ans)),
        f"recall@{k} single": pct(sum(o.recall for o in ans if o.kind == "single"),
                                  sum(o.kind == "single" for o in ans)),
        f"recall@{k} multi": pct(sum(o.recall for o in ans if o.kind == "multi"),
                                 sum(o.kind == "multi" for o in ans)),
    }
    ran = [o for o in outs if o.refused is not None]
    if ran:
        a_ran = [o for o in ran if o.answerable]
        u_ran = [o for o in ran if not o.answerable]
        answered = [o for o in a_ran if not o.refused]
        rows.update({
            "refused when docs have no answer": pct(sum(o.refused for o in u_ran), len(u_ran)),
            "refused although docs answer it": pct(sum(o.refused for o in a_ran), len(a_ran)),
            "answers citing >=1 gold section": pct(sum(o.cited_ok > 0 for o in answered), len(answered)),
            "citations that point to gold": pct(sum(o.cited_ok for o in answered),
                                                sum(o.cited for o in answered)),
        })
        judged = [o for o in a_ran if o.correct is not None]
        if judged:
            rows["answer correct (judge)"] = pct(sum(o.correct == "correct" for o in judged), len(judged))
            rows["answer correct or partial"] = pct(sum(o.correct != "wrong" for o in judged), len(judged))
            rows["answers with unsupported claims"] = pct(sum(bool(o.unsupported) for o in judged), len(judged))
    return rows
