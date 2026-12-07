"""LLM grader for answer correctness and citation support.

Only answerable questions the bot actually answered go to the model. The rest are
decided by rule, so no call is spent on them:
- answerable + refused   -> "wrong" (the docs had the answer)
- unanswerable           -> not graded here; refusal is scored deterministically

The grader sees the question, the reference answer, the bot answer and the excerpts
the bot cited, and returns JSON. Verdicts are cached in runs/<run>/<split>/judge/.
How far to trust them is measured against human grades (see human_grades.py).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import ingest
from .providers import Settings, complete

JUDGE_VERSION = "j1"
VERDICTS = ("correct", "partial", "wrong")

SYSTEM = """You grade answers from a documentation assistant for Odoo Accounting.
You get a question, a reference answer written by a human, the assistant's answer, and the
documentation excerpts the assistant cited (numbered as in its answer).

Verdict:
- correct: contains every key fact of the reference answer and nothing that contradicts it.
  Extra details are fine if they are true according to the excerpts.
- partial: some key facts of the reference are missing, or the answer hedges ("the docs don't
  say") where the reference gives a clear answer, but what it does state is right.
- wrong: contradicts the reference, or misses the main point of the question.

Unsupported: true if any factual sentence in the answer is not backed by the excerpt it cites.

Reply with JSON only, no other text:
{"verdict": "correct|partial|wrong", "unsupported": true|false, "reason": "<one sentence>"}"""


def _excerpts(ans: dict, chunks: dict[str, ingest.Chunk]) -> str:
    """The cited chunks, keeping the [n] numbers the answer used."""
    parts = []
    for n, cid in enumerate(ans["retrieved_ids"], 1):
        if cid in ans["cited_ids"] and cid in chunks:
            parts.append(f"[{n}]\n{chunks[cid].text}")
    return "\n\n---\n\n".join(parts) or "(the answer cited nothing)"


def build_prompt(q: dict, ans: dict, chunks: dict[str, ingest.Chunk]) -> str:
    return (f"Question: {q['question']}\n\nReference answer: {q['answer']}\n\n"
            f"Assistant answer:\n{ans['text']}\n\nCited excerpts:\n\n{_excerpts(ans, chunks)}")


def parse(text: str) -> dict:
    """JSON object in the reply; raises if the verdict is missing or unknown.

    Falls back to reading the three fields one by one, because the model sometimes
    writes valid fields and then trailing junk (seen: `..."reason": "...", "}"}`) or drops
    the closing brace. A missing or unknown verdict still raises: nothing is guessed."""
    start = text.find("{")
    if start < 0:
        raise ValueError(f"no JSON in judge reply: {text[:200]!r}")
    try:
        data = json.loads(text[start:text.rfind("}") + 1])
    except json.JSONDecodeError:
        field = lambda pat: (re.search(pat, text) or [None, ""])[1]  # noqa: E731
        reason = field(r'"reason"\s*:\s*"((?:[^"\\]|\\.)*)"')
        data = {"verdict": field(r'"verdict"\s*:\s*"(\w+)"'),
                "unsupported": field(r'"unsupported"\s*:\s*(true|false)') == "true",
                "reason": json.loads(f'"{reason}"')}
    verdict = str(data.get("verdict", "")).strip().lower()
    if verdict not in VERDICTS:
        raise ValueError(f"bad verdict {verdict!r}")
    return {"verdict": verdict, "unsupported": bool(data.get("unsupported")),
            "reason": str(data.get("reason", "")).strip()}


def grade(s: Settings, q: dict, ans: dict, chunks: dict[str, ingest.Chunk]) -> dict:
    if ans["refused"]:
        return {"verdict": "wrong", "unsupported": False, "reason": "refused although the docs answer it",
                "judge_model": "rule", "judge_version": JUDGE_VERSION}
    reply = complete(s, SYSTEM, build_prompt(q, ans, chunks))
    out = parse(reply.text)
    out.update({"judge_model": s.model, "judge_version": JUDGE_VERSION,
                "input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens})
    return out


def judge_run(split: str, run_name: str, questions: list[dict], runs_dir: Path) -> int:
    """Grade every cached answer of a run that has no verdict yet. Returns how many were graded."""
    from .answer import is_refusal  # current refusal rule, same as the scorer
    s = Settings.from_env("JUDGE_")
    chunks = {c.id: c for c in ingest.load()}
    base = runs_dir / run_name / split
    (base / "judge").mkdir(parents=True, exist_ok=True)
    done = 0
    for q in questions:
        if q["kind"] == "unanswerable":
            continue
        a_path = base / "answers" / f"{q['id']}.json"
        v_path = base / "judge" / f"{q['id']}.json"
        if not a_path.exists() or v_path.exists():
            continue
        ans = json.loads(a_path.read_text(encoding="utf-8"))
        ans["refused"] = is_refusal(ans["text"])
        v = grade(s, q, ans, chunks)
        v_path.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        done += 1
        print(f"  {q['id']} {v['verdict']}{' (unsupported)' if v['unsupported'] else ''}", flush=True)
    return done
