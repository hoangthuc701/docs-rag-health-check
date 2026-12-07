"""Run a question split through retrieval (and optionally the answer model) and score it.

Answers are cached per run in runs/<run>/<split>/answers/<qid>.json, so a run can
be re-scored, inspected or resumed without paying for the same call twice.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path

from . import answer as answer_mod
from .providers import Settings
from .retrieve import Retriever
from .scoring import Outcome, score, summarize

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "data" / "questions"
RUNS = ROOT / "runs"


def load_split(split: str) -> list[dict]:
    path = QUESTIONS / f"{split}.jsonl"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def run(split: str, run_name: str | None, k: int | None = None, limit: int | None = None,
        mode: str | None = None) -> dict:
    """run_name None = retrieval only (free, no API key needed). k None = the run's k, else 5."""
    qs = load_split(split)[:limit]
    settings = Settings.from_env() if run_name else None
    out_dir = RUNS / run_name / split if run_name else None
    if out_dir:
        (out_dir / "answers").mkdir(parents=True, exist_ok=True)
        # a run keeps the retrieval mode and k it started with, so cached answers stay consistent
        meta_path = out_dir / "run.json"
        if meta_path.exists():
            saved = json.loads(meta_path.read_text(encoding="utf-8"))
            for name, given in (("retrieval", mode), ("k", k)):
                if given is not None and given != saved[name]:
                    raise SystemExit(f"run {run_name} used {name}={saved[name]}; start a new run name for {given}")
            mode, k = saved["retrieval"], saved["k"]
        else:
            mode, k = mode or Retriever.default_mode(), k or 5
            meta_path.write_text(json.dumps({"retrieval": mode, "k": k}) + "\n", encoding="utf-8")
    k = k or 5
    retriever = Retriever(mode=mode)

    outcomes: list[Outcome] = []
    answers: dict[str, dict] = {}
    for i, q in enumerate(qs, 1):
        hits = retriever.search(q["question"], k)
        retrieved = [h.chunk.id for h in hits]
        ans = None
        if out_dir:
            cache = out_dir / "answers" / f"{q['id']}.json"
            if cache.exists():
                ans = json.loads(cache.read_text(encoding="utf-8"))
                ans["refused"] = answer_mod.is_refusal(ans["text"])  # current rule, not the one at run time
            else:
                ans = answer_mod.answer(settings, q["question"], hits).to_dict()
                cache.write_text(json.dumps(ans, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"  [{i}/{len(qs)}] {q['id']} {'REFUSED' if ans['refused'] else 'answered'}"
                      f" in {ans['latency_s']}s", flush=True)
            answers[q["id"]] = ans
            retrieved = ans["retrieved_ids"]  # what the model actually saw
        o = score(q, retrieved, ans, k)
        verdict = out_dir / "judge" / f"{q['id']}.json" if out_dir else None
        if verdict and verdict.exists():
            v = json.loads(verdict.read_text(encoding="utf-8"))
            o.correct, o.unsupported = v["verdict"], v.get("unsupported")
        outcomes.append(o)

    table = {"retrieval": retriever.mode}
    table.update(summarize(outcomes, k) if outcomes else {"questions": "0 (no question file yet)"})
    if answers:
        lat = [a["latency_s"] for a in answers.values()]
        tin = sum(a["input_tokens"] for a in answers.values())
        tout = sum(a["output_tokens"] for a in answers.values())
        cost = settings.cost(tin, tout)
        table["model"] = settings.model
        table["latency p50"] = f"{statistics.median(lat):.2f} s"
        table["tokens per question (in/out)"] = f"{tin // len(answers)} / {tout // len(answers)}"
        table["$ per 1k questions"] = f"${cost / len(answers) * 1000:.2f}" if cost is not None else "price not set"

    result = {
        "split": split, "run": run_name, "k": k, "table": table,
        "per_question": [{"id": o.qid, "kind": o.kind, "recall": o.recall, "refused": o.refused,
                          "cited": o.cited, "cited_ok": o.cited_ok, "correct": o.correct,
                          "unsupported": o.unsupported,
                          "failures": o.failures()} for o in outcomes],
    }
    if out_dir:
        (out_dir / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    return result


def print_table(result: dict) -> None:
    title = f"split={result['split']}  run={result['run'] or '(retrieval only)'}"
    print(title)
    print("-" * len(title))
    width = max(len(k) for k in result["table"])
    for key, val in result["table"].items():
        print(f"{key:<{width}}  {val}")
    fails: dict[str, list[str]] = {}
    for row in result["per_question"]:
        for f in row["failures"]:
            fails.setdefault(f, []).append(row["id"])
    if fails:
        print("\nfailures:")
        for f, ids in sorted(fails.items(), key=lambda kv: -len(kv[1])):
            print(f"  {f:<20} {len(ids):>3}  {' '.join(ids)}")
