"""The browser demo's JavaScript search (demo/search.js) must rank like the server's SQLite search."""

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.config import Settings
from app.store import Store
from app.text import query_terms
from demo.build import build, demo_page, export_data
from eval.run import SETS, index_samples, load_dataset

NODE = shutil.which("node")
SEARCH_JS = Path(__file__).resolve().parent.parent / "demo" / "search.js"

# Beyond the eval questions: the cases where normalization and FTS5 tokenization differ most.
EXTRA_QUESTIONS = {
    "en": [
        "Café VPN",  # FTS5 also removes Latin diacritics
        "naïve RÉSUMÉ",  # and folds case
        "doctor's note",  # the apostrophe splits a word
        "18-month warranty, $40 a month",  # hyphens and symbols
        "8:30 to 17:00",  # digits and 1-character terms
        "the of and",  # only stopwords: they are searched for
        "a",
        "",
    ],
    "fa": [
        "آیین‌نامه‌ی مرخصی",  # zero-width non-joiner, alef with madda
        "اتصال VPN سازمانی",  # Latin letters, lowercased by both
        "Café VPN",  # FTS5 also removes Latin diacritics
        "ﻣﺮﺧﺼﻲ ﺍﺳﺘﺤﻘﺎﻗﻲ",  # Arabic presentation forms, as in text extracted from PDFs
        "مُرخَصیِ استعلاجی",  # diacritics
        "٥٠٠ هزار تومان",  # Arabic-Indic digits
        "ضریب 1.4",  # Latin digits and a 1-character term
        "در به از",  # only stopwords: they are searched for
        "ی",
        "",
    ],
}

NODE_SCRIPT = """
const fs = require("fs");
const { createIndex } = require(process.argv[1]);
const index = createIndex(JSON.parse(fs.readFileSync(process.argv[2], "utf8")));
const questions = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const results = questions.map((q) => {
  const terms = index.queryTerms(q);
  return { terms, hits: index.keywordSearch(terms, 10).map((h) => [h.chunk_id, h.score]) };
});
process.stdout.write(JSON.stringify(results));
"""


def ranking(hits: list[tuple[int, float]]) -> list[tuple[float, int]]:
    # Order by score, then id: equal scores may come back in any order.
    return sorted((-round(score, 9), chunk_id) for chunk_id, score in hits)


@pytest.mark.skipif(NODE is None, reason="Node.js runs the demo's JavaScript")
@pytest.mark.parametrize("key", SETS)
def test_browser_search_ranks_like_sqlite(tmp_path, key):
    eval_set = SETS[key]
    store = Store(tmp_path / "demo.db")
    asyncio.run(index_samples(store, Settings(_env_file=None), None, eval_set.samples))
    data = tmp_path / "data.json"
    data.write_text(json.dumps(export_data(store), ensure_ascii=False), encoding="utf-8")
    questions = [item.question for item in load_dataset(eval_set)] + EXTRA_QUESTIONS[key]
    questions_file = tmp_path / "questions.json"
    questions_file.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")

    output = subprocess.run(
        [NODE, "-e", NODE_SCRIPT, str(SEARCH_JS), str(data), str(questions_file)],
        capture_output=True,
        check=True,
    ).stdout
    browser = json.loads(output.decode("utf-8"))

    found = 0
    for question, result in zip(questions, browser, strict=True):
        terms = query_terms(question)
        assert result["terms"] == terms, question
        server = [(h.chunk_id, h.score) for h in store.keyword_search(terms, 10)]
        assert ranking([tuple(h) for h in result["hits"]]) == ranking(server), question
        found += bool(server)
    assert found > len(questions) // 2  # the comparison is not vacuous


def test_demo_page_adds_banner_and_scripts(tmp_path):
    build(tmp_path / "site")
    html = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert "Browser demo" in html and "<title>Document assistant · Demo</title>" in html
    assert html.index("search.js") < html.index("demo.js") < html.index("app.js")
    data = json.loads((tmp_path / "site" / "data.json").read_text(encoding="utf-8"))
    assert sorted(d["title"] for d in data["documents"]) == ["Customer support FAQ", "Leave and remote work policy"]
    assert data["chunks"]
    with pytest.raises(ValueError):
        demo_page("<html></html>")
