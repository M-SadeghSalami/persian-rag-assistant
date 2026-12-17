"""Deterministic grading of generated answers: key facts, citations, refusals and language.

No language model grades another here. Every check is a plain string rule, so anyone can read it
and grade the raw results in eval/results/ again.

- Key facts: each answerable question lists the facts a correct answer must contain, each with
  accepted wordings (eval/dataset-*.json). A fact counts when one of its wordings appears in the
  answer, after the same normalization as search (Persian and Arabic digits become Latin digits,
  Arabic letters become Persian ones), with citation markers and Markdown emphasis removed. A
  number must not be part of a longer number: "9" does not match "19" or "9.5".
- Yes/no questions also name the expected verdict; an answer that opens with the opposite one
  ("No, ..." when the documents say yes) is wrong even if it contains the facts.
- Citations are excerpt numbers in square brackets, such as [1] or [1][2], in any digits.
- A refusal is an answer that says the documents do not contain the answer, in English or Persian.
- Language: the share of Arabic-script letters among all letters decides between Persian and English.
- Format: the prompt asks for plain text, so Markdown bold and 【1】-style citations are counted.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.text import normalize

_CITATION = re.compile(r"[\[【]\s*(\d+(?:\s*[,،;]\s*\d+)*)\s*[\]】]")
_PUNCTUATION = str.maketrans(
    {
        "\u2019": "'",  # right single quotation mark, as in "doesn’t"
        "\u2018": "'",
        "\u02bc": "'",
        "\u2010": "-",  # hyphens and dashes, as in "18‑month" or "3–5"
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u202f": " ",  # narrow and thin spaces, as in "6 pm"
        "\u2009": " ",
        "\u2007": " ",
    }
)
_EMPHASIS = re.compile(r"\*+|_{2,}")  # Markdown bold and italics, as in "does **not** cover"
_SPACES = re.compile(r"\s+")
_WORD = re.compile(r"[^\W_]+")

# Phrases that say the documents do not hold the answer (after prepare()).
REFUSAL_PHRASES = [
    # English
    "don't know",
    "do not know",
    "not in the documents",
    "not in the document",
    "not in the excerpts",
    "not in the provided",
    "not in the passages",
    "not mentioned",
    "not covered in",
    "no information",
    "doesn't contain",
    "does not contain",
    "don't contain",
    "do not contain",
    "couldn't find",
    "could not find",
    "can't find",
    "cannot find",
    "unable to find",
    "unable to answer",
    "can't answer",
    "cannot answer",
    "not provided",
    "not specified",
    "no mention",
    "nothing about",
    "don't have information",
    "do not have information",
    "don't have any information",
    "do not have any information",
    "don't have that information",
    "do not have that information",
    "don't have the information",
    "do not have the information",
    "doesn't provide",
    "does not provide",
    "don't provide",
    "do not provide",
    "not addressed",
    "not discussed",
    "not stated",
    "doesn't mention",
    "does not mention",
    "don't mention",
    "do not mention",
    "doesn't say",
    "does not say",
    "don't say",
    "do not say",
    "no relevant",
    "none of the",
    "no reference",
    "doesn't refer",
    "does not refer",
    "don't refer",
    "do not refer",
    "outside the scope",
    "beyond the scope",
    # Persian
    "وجود ندارد",
    "نیامده",
    "ذکر نشده",
    "اشاره نشده",
    "مطرح نشده",
    "بیان نشده",
    "گفته نشده",
    "مشخص نشده",
    "ارائه نشده",
    "پاسخ داده نشده",
    "جواب داده نشده",
    "پیدا نکردم",
    "پیدا نشد",
    "یافت نشد",
    "نیافتم",
    "اطلاعاتی",
    "اطلاعی ندارم",
    "نمی‌دانم",
    "نمیدانم",
    "نمی‌توانم",
    "نمیتوانم",
    "پاسخی",
    "جوابی",
    "موجود نیست",
    "در دسترس نیست",
    "مشخص نیست",
    "بدون پاسخ",
    "هیچ اشاره",
    "اشاره‌ای",
    "ذکری",
    "صحبتی",
    "مطلبی",
    "نمی‌توان",
]
_YES = {"yes", "yeah", "yep", "correct", "بله", "بلی", "آری", "آره", "درست"}
_NO = {"no", "nope", "incorrect", "خیر", "نه", "نخیر"}


def strip_citations(text: str) -> str:
    return _CITATION.sub(" ", text)


def citations(answer: str) -> list[int]:
    """Excerpt numbers cited in an answer, in order of first appearance."""
    numbers: list[int] = []
    for group in _CITATION.findall(normalize(answer)):
        numbers += [int(n) for n in re.split(r"[^\d]+", group) if n]
    return list(dict.fromkeys(numbers))


def prepare(text: str) -> str:
    """Text as the rules compare it: without citations or emphasis, normalized, with plain punctuation."""
    text = normalize(_EMPHASIS.sub("", strip_citations(text))).translate(_PUNCTUATION)
    return _SPACES.sub(" ", text).strip()


def contains(prepared: str, phrase: str) -> bool:
    """Whether a phrase appears in prepared text, starting at a word boundary.

    A phrase that starts or ends with a digit must not be part of a longer number.
    """
    phrase = prepare(phrase)
    if not phrase:
        return False
    start = r"(?<![\d])(?<![\d][.,/\u066b\u066c])" if phrase[0].isdigit() else r"(?<!\w)"
    end = r"(?![\d])(?![.,/\u066b\u066c][\d])" if phrase[-1].isdigit() else ""
    return re.search(start + re.escape(phrase) + end, prepared) is not None


def contains_any(prepared: str, phrases: Iterable[str]) -> bool:
    return any(contains(prepared, phrase) for phrase in phrases)


def is_refusal(answer: str) -> bool:
    return contains_any(prepare(answer), REFUSAL_PHRASES)


def language(text: str) -> str | None:
    """The answer's language, "fa" or "en", from its share of Arabic-script letters (None: no letters)."""
    letters = [c for c in strip_citations(text) if c.isalpha()]
    if not letters:
        return None
    arabic_script = sum(
        "\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f" or "\ufb50" <= c <= "\ufdff" or "\ufe70" <= c <= "\ufeff"
        for c in letters
    )
    return "fa" if arabic_script / len(letters) >= 0.5 else "en"


def opening_verdict(answer: str) -> str | None:
    """The verdict the answer opens with, "yes" or "no", or None."""
    match = _WORD.search(prepare(answer))
    if not match:
        return None
    word = match.group()
    if word in _YES:
        return "yes"
    if word in _NO:
        return "no"
    return None


@dataclass(frozen=True)
class Grade:
    answerable: bool
    model_answered: bool  # the language model wrote the answer (not a fixed message, a timeout or an error)
    facts_found: int
    facts_total: int
    correct: bool  # answerable: every fact, and no opposite verdict
    refused: bool  # said the documents do not hold the answer (answerable: and gave none of the facts)
    leaked: bool  # out-of-domain: used outside knowledge (a forbidden marker appears)
    cited: tuple[int, ...]
    invalid_citations: int  # cited numbers that match no excerpt
    cited_expected: bool  # a cited excerpt comes from the expected document
    language: str | None
    language_ok: bool | None  # None when the model did not write the answer
    contradicted: bool
    markdown: bool  # the model's answer has Markdown bold or a 【1】-style citation


def grade(record: dict) -> Grade:
    """Grade one line of eval/answers.py output."""
    answerable = record["document"] is not None
    mode = record["mode"]
    answer = record.get("answer") or ""
    model_answered = mode == "llm"
    prepared = prepare(answer) if model_answered else ""
    facts = record.get("facts") or []
    found = sum(contains_any(prepared, alternatives) for alternatives in facts)
    expect = record.get("expect")
    verdict = opening_verdict(answer) if model_answered else None
    contradicted = expect is not None and verdict is not None and verdict != expect

    numbers = tuple(citations(answer)) if model_answered else ()
    files = {source["index"]: source["file"] for source in record.get("sources") or []}
    valid = [n for n in numbers if n in files]
    cited_expected = answerable and any(files[n] == record["document"] for n in valid)

    # The app's fixed "nothing found" message (mode "empty") is a refusal too.
    refused_phrase = mode == "empty" or (model_answered and is_refusal(answer))
    refused = refused_phrase and (not answerable or found == 0)
    leaked = not answerable and model_answered and contains_any(prepared, record.get("forbidden") or [])
    lang = language(answer) if model_answered else None
    return Grade(
        answerable=answerable,
        model_answered=model_answered,
        facts_found=found,
        facts_total=len(facts),
        correct=answerable and model_answered and found == len(facts) and not contradicted,
        refused=refused,
        leaked=leaked,
        cited=numbers,
        invalid_citations=len(numbers) - len(valid),
        cited_expected=cited_expected,
        language=lang,
        language_ok=(lang == record["set"]) if model_answered else None,
        contradicted=contradicted,
        markdown=model_answered and ("**" in answer or "【" in answer),
    )
