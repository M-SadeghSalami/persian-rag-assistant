"""Retrieval quality must not regress: the eval in eval/ runs as a test, with floors a little under
the scores measured when each set was written (keyword search, default settings):

- English set: hit@1 0.86, hit@3 1.00, MRR 0.93, 3 of 5 out-of-domain questions with no results.
- Persian set: hit@1 0.82, hit@3 0.91, MRR 0.86, 3 of 5 out-of-domain questions with no results.
"""

import asyncio
import json
import sys
from collections import Counter

import pytest

import eval.run as retrieval_eval
from app.config import Settings
from eval.run import OUT_OF_DOMAIN, SETS, evaluate, load_dataset, question_types

from .conftest import FakeEmbedder

FLOORS = {  # set: (hit@1, hit@3, MRR, out-of-domain questions with no results)
    "en": (0.81, 0.95, 0.88, 3),
    "fa": (0.77, 0.86, 0.80, 3),
}


@pytest.mark.parametrize("key", SETS)
def test_dataset_covers_every_question_type(key):
    items = load_dataset(SETS[key])
    counts = Counter(item.type for item in items)
    types = question_types(items)
    assert len(types) == 4 and all(counts[t] >= 4 for t in types)
    assert counts[OUT_OF_DOMAIN] >= 5
    assert sum(counts[t] for t in types) >= 15
    for item in items:
        assert (item.document is None) == (item.type == OUT_OF_DOMAIN)


def test_question_types_mean_what_they_say():
    for item in load_dataset(SETS["en"]):
        if item.type == "keywords":
            assert "?" not in item.question and len(item.question.split()) <= 5
        if item.type == "numbers":
            assert any(c.isdigit() for c in item.question)
    # The Persian keyboard and digit variants really use the other code points.
    for item in load_dataset(SETS["fa"]):
        if item.type == "arabic_keyboard":
            assert any(c in item.question for c in "\u064a\u0643")
        if item.type == "digits":
            assert any("0" <= c <= "9" or "\u0660" <= c <= "\u0669" for c in item.question)


@pytest.mark.parametrize("key", SETS)
def test_keyword_retrieval_does_not_regress(tmp_path, key):
    [report], chunks = asyncio.run(evaluate(Settings(_env_file=None), None, tmp_path, k=5, eval_set=SETS[key]))
    min_hit_at_1, min_hit_at_3, min_mrr, min_rejected = FLOORS[key]
    assert chunks > 0
    assert report.hit_at(1) >= min_hit_at_1
    assert report.hit_at(3) >= min_hit_at_3
    assert report.mrr >= min_mrr
    assert report.rejected >= min_rejected
    if key == "fa":
        # Normalization makes keyboard and digit variants as easy to find as plain questions.
        for outcome in report.answerable:
            if outcome.item.type in ("arabic_keyboard", "digits"):
                assert outcome.rank == 1, outcome.item.question


def test_hybrid_evaluation_runs_with_an_embedder(tmp_path):
    reports, _ = asyncio.run(evaluate(Settings(_env_file=None), FakeEmbedder(), tmp_path, k=5))
    assert [r.method for r in reports] == ["keyword", "hybrid"]
    assert len(reports[1].outcomes) == len(load_dataset())


class LoopBoundEmbedder(FakeEmbedder):
    """Like an HTTP client that keeps connections open: it only works in the event loop it first ran in."""

    def __init__(self):
        self.loop = None

    async def embed(self, texts):
        loop = asyncio.get_running_loop()
        self.loop = self.loop or loop
        if loop is not self.loop:
            raise RuntimeError("Event loop is closed")
        return await super().embed(texts)


def test_hybrid_evaluation_of_both_sets_runs_in_one_event_loop(tmp_path, monkeypatch, capsys):
    settings = Settings(_env_file=None, embedding_model="test-embedder")
    monkeypatch.setattr(retrieval_eval, "load_settings", lambda: settings)
    monkeypatch.setattr(retrieval_eval, "build_embedder", lambda settings: LoopBoundEmbedder())
    monkeypatch.setattr(sys, "argv", ["eval.run", "--strict", "--json", str(tmp_path / "r.json")])

    retrieval_eval.main()

    results = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert results["embedding_model"] == "test-embedder"
    assert {key: set(s["methods"]) for key, s in results["sets"].items()} == {
        "en": {"keyword", "hybrid"},
        "fa": {"keyword", "hybrid"},
    }
    assert "not evaluated" not in capsys.readouterr().out
