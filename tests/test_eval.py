"""Retrieval quality must not regress: the eval in eval/ runs as a test with floors a little
under the scores measured when it was written (keyword search, default settings:
hit@1 0.82, hit@3 0.91, MRR 0.86, 3 of 5 out-of-domain questions with no results)."""

import asyncio
from collections import Counter

from app.config import Settings
from eval.run import TYPES, evaluate, load_dataset

from .conftest import FakeEmbedder

MIN_HIT_AT_1 = 0.77
MIN_HIT_AT_3 = 0.86
MIN_MRR = 0.80
MIN_OUT_OF_DOMAIN_REJECTED = 3


def test_dataset_covers_every_question_type():
    items = load_dataset()
    counts = Counter(item.type for item in items)
    assert all(counts[t] >= 4 for t in TYPES)
    assert counts["out_of_domain"] >= 5
    assert sum(counts[t] for t in TYPES) >= 15
    for item in items:
        assert (item.document is None) == (item.type == "out_of_domain")
    # The keyboard and digit variants really use the other code points.
    for item in items:
        if item.type == "arabic_keyboard":
            assert any(c in item.question for c in "\u064a\u0643")
        if item.type == "digits":
            assert any("0" <= c <= "9" or "\u0660" <= c <= "\u0669" for c in item.question)


def test_keyword_retrieval_does_not_regress(tmp_path):
    [report], chunks = asyncio.run(evaluate(Settings(_env_file=None), None, tmp_path, k=5))
    assert chunks > 0
    assert report.hit_at(1) >= MIN_HIT_AT_1
    assert report.hit_at(3) >= MIN_HIT_AT_3
    assert report.mrr >= MIN_MRR
    assert report.rejected >= MIN_OUT_OF_DOMAIN_REJECTED
    # Normalization makes keyboard and digit variants as easy to find as plain questions.
    for outcome in report.answerable:
        if outcome.item.type in ("arabic_keyboard", "digits"):
            assert outcome.rank == 1, outcome.item.question


def test_hybrid_evaluation_runs_with_an_embedder(tmp_path):
    reports, _ = asyncio.run(evaluate(Settings(_env_file=None), FakeEmbedder(), tmp_path, k=5))
    assert [r.method for r in reports] == ["keyword", "hybrid"]
    assert len(reports[1].outcomes) == len(load_dataset())
