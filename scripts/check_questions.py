"""Validate the labeled question set against the chunk index.

Usage: python scripts/check_questions.py [questions.jsonl] [chunks.jsonl]
Exits non-zero and lists every problem found.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "questions" / "draft.jsonl"
CHUNKS = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "var" / "chunks.jsonl"

EXPECTED_COUNTS = {"single": 54, "multi": 18, "unanswerable": 18}
MAX_QUESTIONS_PER_DOC = 3
MAX_COUNTRY_EINVOICING = 4
MAX_QUOTE_LEN = 200
COUNTRY_PREFIX = "accounting/customer_invoices/electronic_invoicing/"


def collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    chunks = {c["id"]: c for c in load_jsonl(CHUNKS)}
    collapsed = {cid: collapse(c["text"]) for cid, c in chunks.items()}
    items = load_jsonl(QUESTIONS)
    errors = []

    ids = collections.Counter(it.get("id") for it in items)
    errors += [f"duplicate id {i} ({n}x)" for i, n in ids.items() if n > 1]

    kinds = collections.Counter(it.get("kind") for it in items)
    if dict(kinds) != EXPECTED_COUNTS:
        errors.append(f"kind counts {dict(kinds)} != {EXPECTED_COUNTS}")

    docs_per_question = collections.Counter()
    country_questions = 0
    for it in items:
        qid, kind = it.get("id"), it.get("kind")
        if not it.get("question"):
            errors.append(f"{qid}: empty question")
        if kind == "unanswerable":
            if it.get("distractor_id") not in chunks:
                errors.append(f"{qid}: unknown distractor_id {it.get('distractor_id')}")
            if not it.get("why_unanswerable") or not it.get("searched"):
                errors.append(f"{qid}: missing why_unanswerable/searched")
            continue

        gold = it.get("gold_ids") or []
        expected_gold = 1 if kind == "single" else 2
        if len(gold) != expected_gold:
            errors.append(f"{qid}: {kind} needs {expected_gold} gold ids, has {len(gold)}")
        for cid in gold + (it.get("also_ok") or []):
            if cid not in chunks:
                errors.append(f"{qid}: unknown chunk id {cid}")
        if not it.get("answer"):
            errors.append(f"{qid}: empty answer")

        evidence = it.get("evidence") or []
        for ev in evidence:
            cid, quote = ev.get("id"), ev.get("quote", "")
            if cid not in chunks:
                errors.append(f"{qid}: evidence on unknown chunk {cid}")
            elif collapse(quote) not in collapsed[cid]:
                errors.append(f"{qid}: quote not found in {cid}: {quote!r}")
            if len(quote) > MAX_QUOTE_LEN:
                errors.append(f"{qid}: quote longer than {MAX_QUOTE_LEN} chars")
            if cid not in gold:
                errors.append(f"{qid}: evidence id {cid} is not a gold id")
        missing = set(gold) - {ev.get("id") for ev in evidence}
        if missing:
            errors.append(f"{qid}: no evidence quote for gold {sorted(missing)}")

        docs = {chunks[g]["doc"] for g in gold if g in chunks}
        for d in docs:
            docs_per_question[d] += 1
        if any(g.startswith(COUNTRY_PREFIX) for g in gold):
            country_questions += 1

    for d, n in sorted(docs_per_question.items()):
        if n > MAX_QUESTIONS_PER_DOC:
            errors.append(f"doc {d} used by {n} questions (max {MAX_QUESTIONS_PER_DOC})")
    if country_questions > MAX_COUNTRY_EINVOICING:
        errors.append(f"{country_questions} questions use country e-invoicing pages (max {MAX_COUNTRY_EINVOICING})")

    if errors:
        print(f"FAIL: {len(errors)} problem(s) in {QUESTIONS}")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print(f"OK: {len(items)} questions {dict(kinds)}, {len(docs_per_question)} docs, max per doc "
          f"{max(docs_per_question.values())}, country e-invoicing {country_questions}")


if __name__ == "__main__":
    main()
