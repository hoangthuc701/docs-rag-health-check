"""Blind human grading of a sample of answers, and agreement with the LLM judge.

1. `sheet` picks n answered questions at random (seeded) and writes
   runs/<run>/<split>/human/sheet.md without the judge's verdicts.
2. A person fills in each "Grade:" line with correct, partial or wrong.
3. `agree` compares those grades with runs/<run>/<split>/judge/ and reports the match rate.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from .answer import is_refusal
from .judge import VERDICTS

SEED = 11
RUBRIC = """Grade each answer against the reference answer:
- correct: has every key fact of the reference, nothing contradicts it (extra true details are fine)
- partial: some key facts missing, or it hedges where the reference is clear; what it says is right
- wrong: contradicts the reference or misses the main point

Write correct, partial or wrong after each "Grade:". Do not look at runs/*/judge/ before you finish."""


def _base(runs_dir: Path, run_name: str, split: str) -> Path:
    return runs_dir / run_name / split


def write_sheet(split: str, run_name: str, questions: list[dict], runs_dir: Path, n: int = 20) -> Path:
    base = _base(runs_dir, run_name, split)
    pool = []
    for q in questions:
        path = base / "answers" / f"{q['id']}.json"
        if q["kind"] != "unanswerable" and path.exists():
            ans = json.loads(path.read_text(encoding="utf-8"))
            if not is_refusal(ans["text"]):  # refusals are graded by rule, nothing to judge
                pool.append((q, ans))
    picked = sorted(random.Random(SEED).sample(pool, min(n, len(pool))), key=lambda p: p[0]["id"])
    out = base / "human" / "sheet.md"
    if out.exists():
        raise SystemExit(f"{out} exists; delete it first if you really want a new sample")
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# Human grading: run {run_name}, split {split}, {len(picked)} answers", "", RUBRIC, ""]
    for q, ans in picked:
        lines += [f"## {q['id']}", "", f"**Question:** {q['question']}", "",
                  f"**Reference:** {q['answer']}", "", "**Answer:**", "", ans["text"], "", "Grade: ", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def read_sheet(path: Path) -> dict[str, str]:
    grades, qid = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            qid = line[3:].strip()
        m = re.match(r"Grade:\s*(\w*)", line)
        if m and qid:
            g = m.group(1).lower()
            if g:
                if g not in VERDICTS:
                    raise SystemExit(f"{qid}: grade {g!r} is not one of {VERDICTS}")
                grades[qid] = g
    return grades


def agreement(split: str, run_name: str, runs_dir: Path) -> dict:
    base = _base(runs_dir, run_name, split)
    human = read_sheet(base / "human" / "sheet.md")
    rows = []
    for qid, h in sorted(human.items()):
        v_path = base / "judge" / f"{qid}.json"
        if not v_path.exists():
            raise SystemExit(f"{qid}: no judge verdict yet; run the judge first")
        rows.append({"id": qid, "human": h, "judge": json.loads(v_path.read_text(encoding="utf-8"))["verdict"]})
    if not rows:
        raise SystemExit("no grades filled in yet")
    same = sum(r["human"] == r["judge"] for r in rows)
    # the pass/fail line most readers care about: is the answer usable (correct) or not
    same_pass = sum((r["human"] == "correct") == (r["judge"] == "correct") for r in rows)
    result = {"graded": len(rows), "exact_agreement": f"{100 * same / len(rows):.0f}%",
              "correct_vs_not_agreement": f"{100 * same_pass / len(rows):.0f}%",
              "disagreements": [r for r in rows if r["human"] != r["judge"]]}
    (base / "human" / "agreement.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
