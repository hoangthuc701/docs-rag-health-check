"""Trim the 90 drafted questions to 80 and split them into dev (50) and test (30).

Dropped by hand (reasons below); the 6 extra single questions are dropped at random.
The split is stratified by kind and seeded, so rerunning gives the same files.

    python scripts/split_questions.py
"""
from __future__ import annotations

import json
import random
from pathlib import Path

QDIR = Path(__file__).resolve().parent.parent / "data" / "questions"
SEED = 7

DROP = {
    "q020": "unanswerable only until the docs list rate providers; too brittle",
    "q065": "'instant' appears elsewhere in the docs; absence is hard to defend",
    "q016": "overlaps q070 (same Ponto chunk)",
    "q079": "may be answerable from one IAP page outside this corpus; doubtful gold",
}
FIX_ANSWER = {
    # 'Fiscal Localization' is not stated in either gold chunk
    "q040": "Only if no journal entry has been posted yet; then another package can be selected.",
}
ADD_ALSO_OK = {
    # found by reading the v1 dev answers: this chunk also says where the gain/loss accounts are set
    "q045": ["accounting/bank/foreign_currency#configure-currencies"],
}
TARGET = {"single": (30, 18), "multi": (10, 6), "unanswerable": (10, 6)}  # (dev, test)


def main() -> None:
    qs = [json.loads(line) for line in (QDIR / "draft.jsonl").open(encoding="utf-8")]
    rng = random.Random(SEED)
    qs = [q for q in qs if q["id"] not in DROP]
    for q in qs:
        if q["id"] in FIX_ANSWER:
            q["answer"] = FIX_ANSWER[q["id"]]
        if q["id"] in ADD_ALSO_OK:
            q["also_ok"] = q.get("also_ok", []) + ADD_ALSO_OK[q["id"]]
    dev, test = [], []
    for kind, (n_dev, n_test) in TARGET.items():
        group = [q for q in qs if q["kind"] == kind]
        rng.shuffle(group)
        group = group[: n_dev + n_test]  # drops the surplus singles at random
        dev += group[:n_dev]
        test += group[n_dev:]
    for name, rows in (("dev", dev), ("test", test)):
        rows.sort(key=lambda q: q["id"])
        with (QDIR / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for q in rows:
                f.write(json.dumps(q, ensure_ascii=False) + "\n")
        print(name, len(rows))


if __name__ == "__main__":
    main()
