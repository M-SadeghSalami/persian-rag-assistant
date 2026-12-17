"""Document and chunk storage on SQLite, with FTS5 keyword search and optional vectors."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .text import normalize

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    filename   TEXT NOT NULL,
    chars      INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id        INTEGER PRIMARY KEY,
    doc_id    INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ord       INTEGER NOT NULL,
    text      TEXT NOT NULL,
    embedding BLOB
);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    norm, tokenize = 'unicode61 remove_diacritics 2'
);
"""


@dataclass(frozen=True)
class Document:
    id: int
    title: str
    filename: str
    chars: int
    chunks: int
    created_at: str


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    doc_id: int
    title: str
    text: str
    score: float


def _fts_query(terms: Sequence[str]) -> str:
    # Terms contain only letters and digits (see text.tokenize), so quoting is safe.
    # A prefix match on longer terms also finds longer forms: "return" matches "returns" and "returned".
    return " OR ".join(f'"{t}"*' if len(t) >= 3 else f'"{t}"' for t in terms)


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:  # commits on success, rolls back on error
                yield db
        finally:
            db.close()

    def add_document(
        self,
        title: str,
        filename: str,
        chunks: Sequence[str],
        embeddings: Sequence[Sequence[float]] | None = None,
    ) -> Document:
        if embeddings is not None and len(embeddings) != len(chunks):
            raise ValueError("one embedding per chunk is required")
        created_at = datetime.now(UTC).isoformat(timespec="seconds")
        chars = sum(len(c) for c in chunks)
        with self._connect() as db:
            doc_id = db.execute(
                "INSERT INTO documents (title, filename, chars, created_at) VALUES (?, ?, ?, ?)",
                (title, filename, chars, created_at),
            ).lastrowid
            for ord_, text in enumerate(chunks):
                blob = None
                if embeddings is not None:
                    blob = np.asarray(embeddings[ord_], dtype=np.float32).tobytes()
                chunk_id = db.execute(
                    "INSERT INTO chunks (doc_id, ord, text, embedding) VALUES (?, ?, ?, ?)",
                    (doc_id, ord_, text, blob),
                ).lastrowid
                db.execute(
                    "INSERT INTO chunks_fts (rowid, norm) VALUES (?, ?)",
                    (chunk_id, normalize(f"{title}\n{text}")),
                )
        return Document(doc_id, title, filename, chars, len(chunks), created_at)

    def list_documents(self) -> list[Document]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT d.*, COUNT(c.id) AS chunks FROM documents d
                   LEFT JOIN chunks c ON c.doc_id = d.id
                   GROUP BY d.id ORDER BY d.id DESC"""
            ).fetchall()
        return [Document(r["id"], r["title"], r["filename"], r["chars"], r["chunks"], r["created_at"]) for r in rows]

    def delete_document(self, doc_id: int) -> bool:
        with self._connect() as db:
            ids = [r[0] for r in db.execute("SELECT id FROM chunks WHERE doc_id = ?", (doc_id,))]
            db.executemany("DELETE FROM chunks_fts WHERE rowid = ?", [(i,) for i in ids])
            return db.execute("DELETE FROM documents WHERE id = ?", (doc_id,)).rowcount > 0

    def count_chunks(self) -> int:
        with self._connect() as db:
            return db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def keyword_search(self, terms: Sequence[str], limit: int) -> list[Hit]:
        """BM25 search over normalized chunk text."""
        if not terms:
            return []
        with self._connect() as db:
            rows = db.execute(
                """SELECT c.id, c.doc_id, d.title, c.text, bm25(chunks_fts) AS score
                   FROM chunks_fts
                   JOIN chunks c ON c.id = chunks_fts.rowid
                   JOIN documents d ON d.id = c.doc_id
                   WHERE chunks_fts MATCH ?
                   ORDER BY score LIMIT ?""",
                (_fts_query(terms), limit),
            ).fetchall()
        # SQLite's bm25() is negative, lower is better; flip it so higher is better.
        return [Hit(r["id"], r["doc_id"], r["title"], r["text"], -r["score"]) for r in rows]

    def vector_search(self, query: Sequence[float], limit: int) -> list[Hit]:
        """Cosine similarity over stored chunk embeddings (brute force: fine for thousands of chunks)."""
        q = np.asarray(query, dtype=np.float32)
        with self._connect() as db:
            rows = db.execute(
                """SELECT c.id, c.doc_id, d.title, c.text, c.embedding FROM chunks c
                   JOIN documents d ON d.id = c.doc_id WHERE c.embedding IS NOT NULL"""
            ).fetchall()
        rows = [r for r in rows if len(r["embedding"]) == q.nbytes]
        if not rows:
            return []
        matrix = np.vstack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])
        norms = np.linalg.norm(matrix, axis=1) * (np.linalg.norm(q) or 1.0)
        scores = matrix @ q / np.where(norms == 0, 1.0, norms)
        best = np.argsort(-scores)[:limit]
        return [
            Hit(rows[i]["id"], rows[i]["doc_id"], rows[i]["title"], rows[i]["text"], float(scores[i])) for i in best
        ]
