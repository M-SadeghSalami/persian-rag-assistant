"""Build the browser demo for GitHub Pages.

    python -m demo.build _site

The demo is the app's own page from app/static with three additions: search.js
(the keyword search in JavaScript), demo.js (answers the page's /api calls in the
browser) and demo.css. data.json holds the two sample documents as the server
indexes them: chunks from the real pipeline and the tokens SQLite FTS5 stored.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from app.config import Settings
from app.rag import NO_DOCUMENTS, NOTHING_FOUND, SEARCH_ONLY
from app.store import Store
from app.text import _CHAR_MAP, STOPWORDS
from eval.run import index_samples

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static"
DEMO = Path(__file__).resolve().parent
REPO = "https://github.com/M-SadeghSalami/persian-rag-assistant"

BANNER = f"""<div class="demo-banner" role="note"><p>
<strong>Browser demo:</strong> search runs in your browser over two fictional sample documents, in search-only
mode without a language model. The full app, with language-model answers, document upload, the bot and the API,
runs with Docker: <a href="{REPO}">code and setup on GitHub</a>
</p></div>"""

DOCS_NOTE = '<p class="hint">Two sample documents are already loaded in this demo.</p>'


def fts5_folding() -> dict[str, object]:
    """How SQLite's unicode61 tokenizer treats the characters a query term can contain.

    Query terms are lowercase letters and digits (text.query_terms). FTS5 tokenizes
    each one again: it removes diacritics from some letters and treats a few letters
    as separators. Both come from SQLite itself, one row per character.
    """
    chars = [chr(c) for c in range(0x30, 0x10000) if not 0xD800 <= c <= 0xDFFF]
    chars = [c for c in chars if re.fullmatch(r"[^\W_]", c) and c.lower() == c]
    db = sqlite3.connect(":memory:")
    db.execute("CREATE VIRTUAL TABLE t USING fts5(x, tokenize = 'unicode61 remove_diacritics 2')")
    db.execute("CREATE VIRTUAL TABLE v USING fts5vocab(t, 'instance')")
    db.executemany("INSERT INTO t (rowid, x) VALUES (?, ?)", [(ord(c), c) for c in chars])
    tokens = {chr(doc): term for term, doc in db.execute("SELECT term, doc FROM v")}
    db.close()
    return {
        "fold": {c: tokens[c] for c in chars if c in tokens and tokens[c] != c},
        "separators": [c for c in chars if c not in tokens],
    }


def export_data(store: Store, top_k: int = 5) -> dict[str, object]:
    """The indexed documents, chunks and FTS5 tokens, and what search.js needs to match the server."""
    db = sqlite3.connect(store.path)
    db.execute("CREATE VIRTUAL TABLE temp.vocab USING fts5vocab(main, chunks_fts, 'instance')")
    tokens: dict[int, list[str]] = {}
    for term, doc in db.execute("SELECT term, doc FROM temp.vocab ORDER BY doc, col, offset"):
        tokens.setdefault(doc, []).append(term)
    chunks = [
        {"id": id_, "doc_id": doc_id, "title": title, "text": text, "tokens": tokens.get(id_, [])}
        for id_, doc_id, title, text in db.execute(
            "SELECT c.id, c.doc_id, d.title, c.text FROM chunks c JOIN documents d ON d.id = c.doc_id ORDER BY c.id"
        )
    ]
    db.close()
    return {
        "documents": [asdict(d) for d in store.list_documents()],
        "chunks": chunks,
        "top_k": top_k,
        "stopwords": sorted(STOPWORDS),
        "char_map": {chr(k): v for k, v in _CHAR_MAP.items()},
        "fts5": fts5_folding(),
        "messages": {"no_documents": NO_DOCUMENTS, "nothing_found": NOTHING_FOUND, "search_only": SEARCH_ONLY},
    }


def demo_page(html: str) -> str:
    """The app's index.html with the demo's banner, note and scripts."""
    edits = [
        ("<title>Document assistant</title>", "<title>Document assistant · Demo</title>"),
        (
            '<link rel="stylesheet" href="style.css">',
            '<link rel="stylesheet" href="style.css">\n  <link rel="stylesheet" href="demo.css">',
        ),
        ("<body>", f'<body class="demo">\n{BANNER}'),
        ("<h2>Documents</h2>", f"<h2>Documents</h2>\n      {DOCS_NOTE}"),
        ('<a href="/docs">API documentation</a>', f'<a href="{REPO}">Code and setup on GitHub</a>'),
        (
            '<script src="app.js"></script>',
            '<script src="search.js"></script>\n  <script src="demo.js"></script>\n  <script src="app.js"></script>',
        ),
    ]
    for old, new in edits:
        if html.count(old) != 1:
            raise ValueError(f"app/static/index.html changed: expected {old!r} once")
        html = html.replace(old, new)
    return html


def build(output: Path) -> None:
    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(STATIC, output)
    for name in ("search.js", "demo.js", "demo.css"):
        shutil.copy2(DEMO / name, output / name)
    index = output / "index.html"
    index.write_text(demo_page(index.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")

    settings = Settings(_env_file=None)
    with TemporaryDirectory() as workdir:
        store = Store(Path(workdir) / "demo.db")
        asyncio.run(index_samples(store, settings, None))
        data = export_data(store, settings.top_k)
    (output / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8", newline="\n")
    (output / ".nojekyll").touch()


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
    build(target)
    print(f"demo built in {target}")
