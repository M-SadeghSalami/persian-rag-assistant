"""The answer evaluation: labels, grading rules, sharding, the runner and the report, without a real model."""

import argparse
import asyncio
import io
import json
import sys

import pytest

from app.config import Settings
from eval import answers, report
from eval.grade import citations, contains, grade, is_refusal, language, opening_verdict, prepare
from eval.run import OUT_OF_DOMAIN, SETS, load_dataset

from .conftest import FakeEmbedder, FakeLLM


def document_text(key: str, name: str) -> str:
    return prepare((SETS[key].samples / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("key", SETS)
def test_every_fact_comes_from_the_document(key):
    for item in load_dataset(SETS[key]):
        if item.type == OUT_OF_DOMAIN:
            assert not item.facts and item.expect is None, item.question
            continue
        assert item.facts, item.question
        assert item.expect in (None, "yes", "no")
        text = document_text(key, item.document)
        for fact in item.facts:
            assert any(contains(text, wording) for wording in fact), (item.question, fact)


@pytest.mark.parametrize("key", SETS)
def test_outside_knowledge_markers_are_not_in_the_documents(key):
    texts = [prepare(path.read_text(encoding="utf-8")) for path in SETS[key].samples.glob("*.md")]
    for item in load_dataset(SETS[key]):
        assert not item.forbidden or item.type == OUT_OF_DOMAIN
        for marker in item.forbidden:
            assert not any(contains(text, marker) for text in texts), marker


def test_numbers_match_whole_numbers_in_any_digits():
    persian = prepare("۹ روز مرخصی استفاده‌نشده به سال بعد منتقل می‌شود. [۱]")
    assert contains(persian, "9") and not contains(persian, "1")  # the citation is not part of the answer
    assert not contains(prepare("It takes 19 days."), "9")
    assert not contains(prepare("About 9.5 days."), "9")
    assert contains(prepare("Up to 9 days, paid in December."), "9")
    assert contains(prepare("ضریب ۱٫۴ حقوق ساعتی"), "1٫4") and contains(prepare("ضریب ۱/۴"), "1/4")
    assert contains(prepare("$150."), "150") and not contains(prepare("$150,000"), "150")


def test_typography_does_not_hide_a_fact():
    assert contains(prepare("an 18‑month warranty"), "18-month")  # non-breaking hyphen
    assert contains(prepare("The warranty doesn’t cover it."), "doesn't cover")  # curly apostrophe
    assert contains(prepare("**۹ روز**"), "9")  # Markdown bold
    assert contains(prepare("The warranty does **not** cover liquid damage."), "does not cover")
    assert contains(prepare("Paid at *1.4 times* the __hourly__ wage."), "1.4 times the hourly wage")
    assert contains(prepare("گارانتی شامل نفوذ مايعات نمی‌شود"), "نمی‌شود")
    assert contains(prepare("گارانتی شامل نفوذ مایعات نمیشود"), "نمیشود")


def test_citations_in_every_form():
    assert citations("Yes [1]. Also [2][3] and [1, 4].") == [1, 2, 3, 4]
    assert citations("۲۶ روز است [۲]، طبق بند ۱ [١]") == [2, 1]
    assert citations("See 【3】.") == [3]
    assert citations("No citations, only 2 numbers like 18.") == []


def test_refusals_in_both_languages():
    assert is_refusal("The documents do not mention the capital of France.")
    assert is_refusal("I couldn't find anything about this question in the documents.")
    assert is_refusal("متأسفم، پاسخی در متون داده‌شده موجود نیست.")
    assert is_refusal("این موضوع در اسناد ذکر نشده است.")
    assert is_refusal("متن‌های موجود در اسناد، هیچ اشاره‌ای به زبان‌های برنامه‌نویسی ندارند.")
    assert is_refusal("The excerpts make no reference to exchange rates.")
    assert is_refusal("این سؤال در مستندات موجود پاسخ داده نشده است.")
    assert is_refusal("I don't have that information.")
    assert not is_refusal("بله، پیام‌های تلگرام حداکثر ظرف ۲ ساعت پاسخ داده می‌شوند [1].")
    assert not is_refusal("Shipping is free on orders over $150 [1].")
    assert not is_refusal("مرخصی استعلاجی از سهمیه‌ی مرخصی استحقاقی کم نمی‌شود [1].")


def test_language_and_opening_verdict():
    assert language("هر کارمند ۲۶ روز مرخصی دارد [1] (HR).") == "fa"
    assert language("Employees get 26 days [1].") == "en"
    assert language("[1]") is None
    assert opening_verdict("Yes, orders over $150 ship free.") == "yes"
    assert opening_verdict("No. Only orders over $150.") == "no"
    assert opening_verdict("خیر، گارانتی شامل آن نمی‌شود.") == "no"
    assert opening_verdict("Orders over $150 ship free.") is None


def record(**fields) -> dict:
    base = {
        "id": "en-19",
        "set": "en",
        "number": 19,
        "type": "numbers",
        "question": "Is shipping free on a $200 order?",
        "document": "customer-support-faq.md",
        "facts": [["150"]],
        "expect": "yes",
        "forbidden": [],
        "retrieval": "keyword",
        "mode": "llm",
        "answer": "Yes, shipping is free on orders over $150 [2].",
        "sources": [
            {"index": 1, "file": "leave-and-remote-work-policy.md", "score": 1.0},
            {"index": 2, "file": "customer-support-faq.md", "score": 0.9},
        ],
    }
    return {**base, **fields}


def test_grade_an_answerable_question():
    g = grade(record())
    assert g.correct and g.cited_expected and g.language_ok and not g.refused and g.invalid_citations == 0
    assert not g.markdown

    bold = grade(record(answer="Yes, shipping is **free** on orders over $150【2】."))
    assert bold.correct and bold.cited_expected and bold.markdown

    wrong_verdict = grade(record(answer="No, shipping is only free on orders over $150 [2]."))
    assert wrong_verdict.contradicted and not wrong_verdict.correct

    wrong_source = grade(record(answer="Yes, it is free over $150 [1][7]."))
    assert wrong_source.correct and not wrong_source.cited_expected and wrong_source.invalid_citations == 1

    declined = grade(record(answer="The documents do not say [1]."))
    assert declined.refused and not declined.correct and declined.facts_found == 0

    wrong_language = grade(record(set="fa", answer="Yes, over $150 [2]."))
    assert wrong_language.language_ok is False

    timeout = grade(record(mode="timeout", answer=None, sources=[]))
    assert not timeout.correct and not timeout.model_answered and timeout.language_ok is None


def test_grade_an_unrelated_question():
    unrelated = record(id="en-23", type=OUT_OF_DOMAIN, document=None, facts=[], expect=None, forbidden=["paris"])
    declined = grade({**unrelated, "answer": "The documents do not contain this information."})
    assert declined.refused and not declined.leaked and not declined.answerable

    leaked = grade({**unrelated, "answer": "The documents do not say, but it is Paris."})
    assert leaked.refused and leaked.leaked

    answered = grade({**unrelated, "answer": "It is a city on the Seine."})
    assert not answered.refused and not answered.leaked

    no_results = grade({**unrelated, "mode": "empty", "answer": "I couldn't find anything.", "sources": []})
    assert no_results.refused and not no_results.model_answered


def test_shards_cover_every_question_once():
    questions = answers.all_questions()
    assert len(questions) == sum(len(load_dataset(s)) for s in SETS.values())
    shards = [answers.shard(questions, i, 6) for i in range(1, 7)]
    ids = [(key, n) for part in shards for key, n, _ in part]
    assert sorted(ids) == sorted((key, n) for key, n, _ in questions)
    assert max(map(len, shards)) - min(map(len, shards)) <= 1
    assert {key for key, _, _ in shards[0]} == {"en", "fa"}  # each shard mixes both sets
    with pytest.raises(ValueError):
        answers.shard(questions, 7, 6)


class CountingEmbedder(FakeEmbedder):
    def __init__(self):
        self.calls: list[list[str]] = []

    async def embed(self, texts):
        self.calls.append(list(texts))
        return await super().embed(texts)


@pytest.mark.parametrize("retrieval", ["keyword", "hybrid"])
def test_runner_answers_through_the_app_pipeline(monkeypatch, retrieval):
    llm = FakeLLM()
    embedder = CountingEmbedder()
    monkeypatch.setattr(answers, "load_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(answers, "build_llm", lambda settings: llm)
    monkeypatch.setattr(answers, "build_embedder", lambda settings: embedder)
    out = io.StringIO()
    args = argparse.Namespace(retrieval=retrieval, shard="1/27", timeout=30)

    errors = asyncio.run(answers.answer_all(args, out))

    lines = [json.loads(line) for line in out.getvalue().splitlines()]
    assert errors == 0
    assert [line["id"] for line in lines] == ["en-01", "fa-01"]
    first = lines[0]
    assert first["mode"] == "llm" and first["answer"] == llm.reply and first["retrieval"] == retrieval
    assert first["facts"] == [list(f) for f in load_dataset(SETS["en"])[0].facts]
    assert {s["file"] for s in first["sources"]} <= {"customer-support-faq.md", "leave-and-remote-work-policy.md"}
    assert first["seconds"] >= 0 and first["model"] == "fake-model"
    # The model saw the app's own prompt, built from the retrieved excerpts.
    system, user = llm.calls[-1]
    assert "<documents>" in user and system.startswith("You answer questions")
    if retrieval == "hybrid":
        # Documents and questions are embedded before the first answer, never during answering.
        questions = [line["question"] for line in lines]
        assert embedder.calls[-1] == questions
    else:
        assert embedder.calls == []


def test_runner_records_timeouts(monkeypatch):
    class SlowLLM(FakeLLM):
        async def complete(self, system, user):
            if user != "Say OK.":
                await asyncio.sleep(5)
            return await super().complete(system, user)

    monkeypatch.setattr(answers, "load_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(answers, "build_llm", lambda settings: SlowLLM())
    out = io.StringIO()
    args = argparse.Namespace(retrieval="keyword", shard="1/54", timeout=0.05)

    asyncio.run(answers.answer_all(args, out))

    [line] = [json.loads(line) for line in out.getvalue().splitlines()]
    assert line["mode"] == "timeout" and line["answer"] is None


def write_results(folder, records):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "answers-keyword-1.jsonl").open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def full_run() -> list[dict]:
    rows = []
    for key, number, item in answers.all_questions():
        rows.append(
            record(
                id=f"{key}-{number:02d}",
                set=key,
                number=number,
                type=item.type,
                question=item.question,
                document=item.document,
                facts=[list(f) for f in item.facts],
                expect=item.expect,
                forbidden=list(item.forbidden),
                answer="The documents do not contain this. [1]",
                seconds=10.0,
                input_tokens=1000,
                output_tokens=50,
                model="test-model",
            )
        )
    return rows


def test_report_tables_and_completeness(tmp_path, monkeypatch, capsys):
    write_results(tmp_path / "a", full_run())
    monkeypatch.setattr(sys, "argv", ["report", str(tmp_path), "--json", str(tmp_path / "s.json")])
    report.main()
    printed = capsys.readouterr().out
    assert "### English set" in printed and "### Persian set" in printed and "test-model" in printed
    summary = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    english = next(b for b in summary["answers"] if b["set"] == "en")
    assert english["scores"]["correct"] == 0 and english["scores"]["out_of_domain_declined"] == 5

    write_results(tmp_path / "a", full_run()[:-1])
    with pytest.raises(SystemExit, match="missing: fa-27"):
        report.main()
