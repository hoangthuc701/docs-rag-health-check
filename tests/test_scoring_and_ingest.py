import pytest

from docs_rag.answer import REFUSAL, parse
from docs_rag.human_grades import read_sheet
from docs_rag.ingest import Chunk, clean_block, find_headings
from docs_rag.judge import parse as judge_parse
from docs_rag.retrieve import Hit
from docs_rag.scoring import retrieval_recall, score, summarize


def q(kind="single", gold=("a",), also=()):
    return {"id": "q1", "kind": kind, "gold_ids": list(gold), "also_ok": list(also)}


def test_recall_single_and_also_ok():
    assert retrieval_recall(q(), ["x", "a"]) == 1
    assert retrieval_recall(q(), ["x", "y"]) == 0
    assert retrieval_recall(q(also=["b"]), ["b"]) == 1


def test_recall_multi_counts_each_gold():
    assert retrieval_recall(q("multi", ("a", "b")), ["a", "z"]) == 0.5
    assert retrieval_recall(q("multi", ("a", "b")), ["b", "a"]) == 1
    assert retrieval_recall(q("unanswerable", ()), ["a"]) is None


def test_recall_only_top_k():
    assert retrieval_recall(q(), ["1", "2", "3", "4", "5", "a"], k=5) == 0


def test_failures_and_summary():
    ok = score(q(), ["a"], {"refused": False, "cited_ids": ["a"]})
    off = score(q(), ["a"], {"refused": False, "cited_ids": ["x"]})
    leak = score(q("unanswerable", ()), ["a"], {"refused": False, "cited_ids": ["a"]})
    assert ok.failures() == []
    assert off.failures() == ["citation_off_gold"]
    assert leak.failures() == ["no_refusal"]
    t = summarize([ok, off, leak])
    assert t["refused when docs have no answer"] == "0.0%"
    assert t["citations that point to gold"] == "50.0%"


def test_parse_citations_and_refusal():
    hits = [Hit(Chunk(c, "d", [], "", 1, 1), 1.0, i + 1) for i, c in enumerate(["a", "b"])]
    assert parse("Do X [2]. Then Y [1][2]. Z [7].", hits) == (False, ["b", "a"], [7])
    assert parse(REFUSAL, hits)[0] is True
    # a cited answer that hedges about missing details is an answer, not a refusal
    assert parse(f"It takes up to 24 hours [1]. For other causes, {REFUSAL.lower()}", hits)[0] is False


def test_judge_parse_and_failure_labels():
    v = judge_parse('Sure.\n{"verdict": "Partial", "unsupported": true, "reason": "misses X"}')
    assert v == {"verdict": "partial", "unsupported": True, "reason": "misses X"}
    junk = '{"verdict": "correct", "unsupported": false, "reason": "lists (A, B) \\"ok\\".", "}"}'
    assert judge_parse(junk) == {"verdict": "correct", "unsupported": False, "reason": 'lists (A, B) "ok".'}
    assert judge_parse('{"verdict": "wrong", "unsupported": false, "reason": "cut off')["verdict"] == "wrong"
    with pytest.raises(ValueError):
        judge_parse('{"verdict": "fine"}')
    o = score(q(), ["a"], {"refused": False, "cited_ids": ["a"]})
    o.correct, o.unsupported = "partial", True
    assert o.failures() == ["answer_partial", "unsupported_claim"]


def test_read_human_sheet(tmp_path):
    p = tmp_path / "sheet.md"
    p.write_text("## q1\n\nGrade: correct\n\n## q2\n\nGrade: \n\n## q3\nGrade: Wrong\n", encoding="utf-8")
    assert read_sheet(p) == {"q1": "correct", "q3": "wrong"}


def test_headings_and_markup():
    lines = ["=====", "Title", "=====", "", "Intro", "", "Sub", "---", "", "body"]
    assert [(t, s) for _, s, t in find_headings(lines)] == [("Title", "o="), ("Sub", "u-")]
    text = clean_block([".. note::", "   Go to :menuselection:`Accounting -->", "   Settings` and click",
                        "   :guilabel:`Save`.", ".. image:: x.png", "   :alt: x", "", "After."])
    assert text == "Note:\nGo to Accounting >\nSettings and click\nSave.\n\nAfter."
