"""Command line.

    python -m docs_rag index                      # rebuild var/chunks.jsonl from data/odoo
    python -m docs_rag ask "how do I ...?"        # one question, answer with citations
    python -m docs_rag serve                      # web UI on http://127.0.0.1:8000
    python -m docs_rag eval --split dev           # retrieval only, free
    python -m docs_rag eval --split dev --run v0  # retrieval + answers (calls the model)
    python -m docs_rag judge --split dev --run v0 # grade cached answers (JUDGE_* in .env, else LLM_*)
    python -m docs_rag human-sheet --split dev --run v0   # blind sample of 20 for a person to grade
    python -m docs_rag human-agree --split dev --run v0   # person vs judge agreement
"""
from __future__ import annotations

import argparse
import sys

from . import ingest


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="docs_rag")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index", help="rebuild the chunk list")
    a = sub.add_parser("ask", help="answer one question")
    a.add_argument("question")
    a.add_argument("-k", type=int, default=8)
    w = sub.add_parser("serve", help="web UI on http://127.0.0.1:8000")
    w.add_argument("--port", type=int, default=8000)
    e = sub.add_parser("eval", help="score a question split")
    e.add_argument("--split", default="dev")
    e.add_argument("--run", help="run name; omit to score retrieval only")
    e.add_argument("-k", type=int, help="chunks per question; default: the run's k, else 5")
    e.add_argument("--limit", type=int)
    for cmd in (a, e):
        cmd.add_argument("--retrieval", choices=["bm25", "dense", "hybrid"],
                         help="default: RETRIEVAL in .env, else hybrid")
    graders = [sub.add_parser(name, help=h) for name, h in (
        ("judge", "LLM-grade the cached answers of a run"),
        ("human-sheet", "write a blind grading sheet"),
        ("human-agree", "compare human grades with the judge"))]
    for cmd in graders:
        cmd.add_argument("--split", default="dev")
        cmd.add_argument("--run", required=True)
    graders[1].add_argument("-n", type=int, default=20)
    args = p.parse_args(argv)

    if args.cmd in ("judge", "human-sheet", "human-agree"):
        import json
        from .evaluate import RUNS, load_split
        qs = load_split(args.split)
        if args.cmd == "judge":
            from .judge import judge_run
            print(f"graded {judge_run(args.split, args.run, qs, RUNS)} new answers")
        elif args.cmd == "human-sheet":
            from .human_grades import write_sheet
            print(write_sheet(args.split, args.run, qs, RUNS, args.n))
        else:
            from .human_grades import agreement
            print(json.dumps(agreement(args.split, args.run, RUNS), indent=2))
        return 0

    if args.cmd == "serve":
        import uvicorn
        uvicorn.run("docs_rag.web:app", host="127.0.0.1", port=args.port)
        return 0

    if args.cmd == "index":
        chunks = ingest.build()
        path = ingest.save(chunks)
        print(f"{len(chunks)} chunks -> {path}")
        return 0

    if args.cmd == "ask":
        from .answer import answer
        from .providers import Settings
        from .retrieve import Retriever
        hits = Retriever(mode=args.retrieval).search(args.question, args.k)
        ans = answer(Settings.from_env(), args.question, hits)
        print(ans.text, "\n")
        for h in hits:
            mark = "*" if h.chunk.id in ans.cited_ids else " "
            print(f" {mark}[{h.rank}] {h.chunk.id}")
        print(f"\n{ans.latency_s}s, {ans.input_tokens}/{ans.output_tokens} tokens, {ans.model}")
        return 0

    if args.cmd == "eval":
        from .evaluate import print_table, run
        print_table(run(args.split, args.run, args.k, args.limit, args.retrieval))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
