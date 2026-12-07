# Docs RAG health check: Odoo Accounting

A question-answering bot over the Odoo Accounting user docs (96 pages, 682 sections), and the
part that matters more: **a measured health check** of it. Every number below comes from a script
in this repo and can be re-run.

**Result on the held-out test set (run once, after all tuning on dev):**
83% of answerable questions fully correct, 100% correct or partly correct, 0 refusals when the
docs had the answer, 6/6 refusals when they did not, every answer cites the docs, $0.48 per
1,000 questions.

## What the bot does

1. Splits the docs by heading into sections; each section keeps its heading path.
2. Finds the 8 best sections for a question: keyword search (BM25) and local embeddings
   (`bge-small-en-v1.5`, no API cost) merged by rank.
3. A model (Claude Haiku 5.5) answers **only** from those sections, cites each fact as `[n]`,
   and says `I could not find this in the documentation.` when they do not hold the answer.

![Answer with numbered citations; clicking [7] opens the source section](screenshots/answer-with-citations.png)

When the docs don't cover the question, it says so instead of guessing:

![Refusal for a question the docs don't answer](screenshots/refusal.png)

## How it was measured

- **80 questions** written from the docs, each labeled with the section(s) that hold the answer:
  single-section, two-section, and 16 that the docs do **not** answer (the bot must refuse).
  Drafted with an LLM; a script checks every label and quote against the source; 4 were dropped
  and 1 reference answer corrected by hand.
- Split into **dev (50)** for tuning and **test (30)**, run once at the end and never tuned on.
- Scores that need no model: retrieval recall, refusal rates, whether citations point to the
  labeled sections, latency, tokens, cost.
- Answer correctness (correct / partial / wrong against the reference answer) is graded by an
  LLM judge. See the limits below.

## Results

Dev set (40 answerable + 10 unanswerable), same scorer for every row:

| Version | Needed sections found | Correct | Correct or partial | Refused although docs answer it | Refused when docs don't | $ / 1k questions | p50 latency |
|---|---|---|---|---|---|---|---|
| v0: keyword search, top 5 | 76.2% | 65.0% | 82.5% | 15.0% | 90% | $0.33 | 2.2 s |
| v1: + embeddings, top 5 | 90.0% | 82.5% | 97.5% | 2.5% | 90% | $0.35 | 2.4 s |
| v2: + embeddings, top 8 | 92.5% | 87.5% | 97.5% | 2.5% | 90% | $0.48 | 2.2 s |

Test set, v2, run once (24 answerable + 6 unanswerable):

| Needed sections found | Correct | Correct or partial | Refused although docs answer it | Refused when docs don't | Answers citing a labeled section | $ / 1k questions | p50 latency |
|---|---|---|---|---|---|---|---|
| 93.8% (single 100%, two-section 75%) | 83.3% | 100% | 0% | 100% | 100% | $0.48 | 2.8 s |

Dev 87.5% vs test 83.3% correct: no sign that tuning overfit the dev set.

## What was wrong, and what fixed it

| Failure (dev) | v0 | After fix | Fix |
|---|---|---|---|
| Refused although the docs answer it | 6 of 40 | 1 | Embeddings. Keyword search missed sections worded differently from the question; the bot then rightly refused on what it was given. |
| Needed section not in the results | 12 | 4 | Embeddings, then 8 sections instead of 5 (2 more answers fixed, cost +37%). |
| Partial answer | 7 | 4 | Same fixes: 5 of 6 partials at v1 were retrieval misses, not prompt problems. |
| Answered a question the docs don't answer | 1 | 1 | Not fixed, see q081 below. |

Problems found in the **measurement**, not the bot. Each would have made a report wrong:

- **The refusal check was wrong.** Two correct, cited answers also said "the docs don't cover the
  rest" and were counted as refusals. Rule now: a refusal cites nothing. All runs re-scored.
- **"Citations off the labeled section" is a weak signal.** Of 9 dev answers flagged at v1, read
  by hand: 6 cite an extra section that does support the sentence, 2 follow from retrieval misses,
  1 was a missing label (q045, fixed and noted in `scripts/split_questions.py`). The test set's 74% "citations to labeled sections" understates
  citation quality for the same reason.
- **q081** (docs don't answer it): the bot gives one cited, true fact and says the rest is not in
  the docs. It is scored as "did not refuse". Kept strict on purpose.

What still fails, on test: 3 of the 4 partial answers are two-part questions where the section
for the second part was not retrieved. The bot then says that part is not in the docs instead
of inventing it. Next fix to try: split two-part questions into two searches.

## Limits: read before trusting the numbers

- **The judge is not validated against human grades yet.** It is the same model as the bot
  (Haiku judging Haiku), and it flagged 0 unsupported claims in the 136 answers it read, which is more likely
  leniency than perfection. The tooling for a blind human check is here (`human-sheet`,
  `human-agree`); the 20-answer sample in `runs/v2-hybrid-k8/dev/human/sheet.md` is ungraded.
- **Small sets.** 24 answerable test questions: one answer moves "correct" by about 4 points.
- **One model on test.** A second model was planned; it was unavailable from the provider at
  run time.
- English docs, one product, one docs version (Odoo 20.0).

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env          # add an API key; any Messages-API or Chat-Completions endpoint works
python -m docs_rag index
python -m docs_rag ask "How do I reset a tax return to draft?"
python -m docs_rag serve                               # web UI on http://127.0.0.1:8000
python -m docs_rag eval --split dev                    # retrieval only, free
python -m docs_rag eval --split dev --run mine -k 8    # answers, cached in runs/mine/
python -m docs_rag judge --split dev --run mine        # LLM grading (JUDGE_* in .env, else LLM_*)
python -m pytest -q
```

Every answer and verdict is cached as JSON under `runs/`, so any number can be traced to the
question, the sections retrieved, the answer and the grade.

## Layout

```
docs_rag/      ingest (chunking), retrieve (BM25 / embeddings / hybrid), answer, scoring,
               evaluate, judge, human_grades, web (FastAPI UI)
data/odoo/     source docs (CC BY-SA 4.0, see data/odoo/README.md)
data/questions dev.jsonl, test.jsonl, draft.jsonl (all 90 drafted questions)
runs/          v0, v1-hybrid, v2-hybrid-k8 on dev; test-haiku-k8 on test
scripts/       fetch the docs, check and split the questions
```

Code: MIT. Docs in `data/odoo/`: © Odoo S.A. and contributors, CC BY-SA 4.0.
