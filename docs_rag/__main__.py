"""Command line.

    python -m docs_rag index                      # rebuild var/chunks.jsonl from data/odoo
    python -m docs_rag ask "how do I ...?"        # one question, answer with citations
    python -m docs_rag eval --split dev           # retrieval only, free
    python -m docs_rag eval --split dev --run v0  # retrieval + answers (calls the model)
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
    a.add_argument("-k", type=int, default=5)
    e = sub.add_parser("eval", help="score a question split")
    e.add_argument("--split", default="dev")
    e.add_argument("--run", help="run name; omit to score retrieval only")
    e.add_argument("-k", type=int, default=5)
    e.add_argument("--limit", type=int)
    for cmd in (a, e):
        cmd.add_argument("--retrieval", choices=["bm25", "dense", "hybrid"],
                         help="default: RETRIEVAL in .env, else hybrid")
    args = p.parse_args(argv)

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
