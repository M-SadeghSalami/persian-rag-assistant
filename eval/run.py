"""Retrieval evaluation on the sample documents.

    python -m eval.run              # both question sets, report in the terminal
    python -m eval.run --set fa     # only the Persian set
    python -m eval.run --markdown   # the same report as Markdown (CI writes it to the job summary)

There are two question sets. The English set (dataset-en.json) asks about the English sample
documents in samples/. The Persian set (dataset-fa.json) asks about their Persian versions in
samples/fa/ and adds what Persian text needs: questions typed on an Arabic keyboard and
questions with Persian, Arabic or Latin digits. Each set is indexed in its own database, so its
scores depend only on its own documents.

Each question names the sample document that answers it and a phrase the retrieved chunk must
contain. A question is found at rank r when the r-th search result is a chunk of that document
containing the phrase. Out-of-domain questions should find nothing.

Keyword search (BM25) is always evaluated. Hybrid search is evaluated too when an embedding
model is configured (EMBEDDING_MODEL, see .env.example); it calls that service.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings, load_settings
from app.llm import Embedder, LLMError, build_embedder
from app.rag import RAGService
from app.store import Store
from app.text import normalize

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
HERE = Path(__file__).resolve().parent
OUT_OF_DOMAIN = "out_of_domain"


@dataclass(frozen=True)
class EvalSet:
    key: str
    name: str
    dataset: Path
    samples: Path


SETS = {
    "en": EvalSet("en", "English", HERE / "dataset-en.json", SAMPLES),
    "fa": EvalSet("fa", "Persian", HERE / "dataset-fa.json", SAMPLES / "fa"),
}


@dataclass(frozen=True)
class Item:
    type: str
    question: str
    document: str | None
    answer_contains: str | None


@dataclass(frozen=True)
class Outcome:
    item: Item
    rank: int | None  # rank of the first correct chunk; None when it is not in the results
    results: int


@dataclass(frozen=True)
class Report:
    method: str
    outcomes: list[Outcome]

    @property
    def answerable(self) -> list[Outcome]:
        return [o for o in self.outcomes if o.item.document]

    @property
    def out_of_domain(self) -> list[Outcome]:
        return [o for o in self.outcomes if not o.item.document]

    def hit_at(self, k: int) -> float:
        return sum(o.rank is not None and o.rank <= k for o in self.answerable) / len(self.answerable)

    @property
    def mrr(self) -> float:
        return sum(1 / o.rank for o in self.answerable if o.rank) / len(self.answerable)

    @property
    def rejected(self) -> int:
        """Out-of-domain questions for which search returned nothing."""
        return sum(o.results == 0 for o in self.out_of_domain)


def load_dataset(eval_set: EvalSet = SETS["en"]) -> list[Item]:
    return [Item(**row) for row in json.loads(eval_set.dataset.read_text(encoding="utf-8"))]


def question_types(items: list[Item]) -> list[str]:
    """The types of the questions with an answer, in the order they first appear."""
    return list(dict.fromkeys(item.type for item in items if item.type != OUT_OF_DOMAIN))


async def index_samples(
    store: Store, settings: Settings, embedder: Embedder | None, samples: Path = SAMPLES
) -> dict[int, str]:
    """Index every sample document in a folder; returns document id -> file name."""
    service = RAGService(store, None, embedder, chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)
    names = {}
    for path in sorted(samples.glob("*.md")):
        document = await service.add_document(path.name, path.read_bytes())
        names[document.id] = path.name
    return names


async def run(method: str, service: RAGService, names: dict[int, str], items: list[Item], k: int) -> Report:
    outcomes = []
    for item in items:
        hits = await service.search(item.question, limit=k)
        rank = None
        if item.document and item.answer_contains:
            phrase = normalize(item.answer_contains)
            rank = next(
                (i for i, h in enumerate(hits, 1) if names[h.doc_id] == item.document and phrase in normalize(h.text)),
                None,
            )
        outcomes.append(Outcome(item, rank, len(hits)))
    return Report(method, outcomes)


async def evaluate(
    settings: Settings, embedder: Embedder | None, workdir: Path, k: int, eval_set: EvalSet = SETS["en"]
) -> tuple[list[Report], int]:
    """Index a set's samples in a fresh database and run its questions; returns the reports and the chunk count."""
    store = Store(workdir / f"eval-{eval_set.key}.db")
    names = await index_samples(store, settings, embedder, eval_set.samples)
    items = load_dataset(eval_set)
    reports = [await run("keyword", RAGService(store), names, items, k)]
    if embedder is not None:
        reports.append(await run("hybrid", RAGService(store, None, embedder), names, items, k))
    return reports, store.count_chunks()


def render(eval_set: EvalSet, reports: list[Report], settings: Settings, chunks: int, k: int, markdown: bool) -> str:
    first = reports[0]
    documents = len(list(eval_set.samples.glob("*.md")))
    lines = [f"### {eval_set.name} set", ""] if markdown else [f"{eval_set.name} set", ""]
    lines += [
        f"{len(first.answerable)} questions with an answer and {len(first.out_of_domain)} out-of-domain questions "
        f"over {documents} sample documents ({chunks} chunks; chunk size {settings.chunk_size}, "
        f"overlap {settings.chunk_overlap}; top {k} results).",
        "",
    ]
    header = ["method", "hit@1", "hit@3", "MRR", "out-of-domain with no results"]
    rows = [
        [r.method, f"{r.hit_at(1):.2f}", f"{r.hit_at(3):.2f}", f"{r.mrr:.2f}", f"{r.rejected}/{len(r.out_of_domain)}"]
        for r in reports
    ]
    if markdown:
        lines += ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        lines += ["| " + " | ".join(row) + " |" for row in rows]
    else:
        widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
        lines += ["  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)) for row in [header, *rows]]
    lines.append("")
    bullet = "- " if markdown else "  "
    types = question_types([o.item for o in first.outcomes])
    for report in reports:
        found = Counter(o.item.type for o in report.answerable if o.rank is not None and o.rank <= 3)
        total = Counter(o.item.type for o in report.answerable)
        by_type = ", ".join(f"{t} {found[t]}/{total[t]}" for t in types)
        lines += [f"{report.method}, hit@3 by question type: {by_type}", ""]
        missed = [o for o in report.answerable if o.rank != 1]
        if missed:
            lines.append(f"{report.method}, not ranked first:")
            for o in missed:
                where = "not in the results" if o.rank is None else f"rank {o.rank}"
                lines.append(f"{bullet}[{o.item.type}] {o.item.question} ({where})")
            lines.append("")
        noisy = [o for o in report.out_of_domain if o.results]
        if noisy:
            lines.append(f"{report.method}, out-of-domain questions that returned results:")
            lines += [f"{bullet}{o.item.question} ({o.results} results)" for o in noisy]
            lines.append("")
    return "\n".join(line.rstrip() for line in lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--set", choices=[*SETS, "all"], default="all", help="question set (default: all)")
    parser.add_argument("--markdown", action="store_true", help="print a Markdown report")
    parser.add_argument("-k", type=int, default=None, help="results per question (default: TOP_K)")
    parser.add_argument("--chunk-size", type=int, default=None)
    parser.add_argument("--chunk-overlap", type=int, default=None)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    settings = load_settings()
    overrides = {"chunk_size": args.chunk_size, "chunk_overlap": args.chunk_overlap}
    settings = settings.model_copy(update={key: value for key, value in overrides.items() if value is not None})
    k = args.k or settings.top_k
    embedder = build_embedder(settings)
    note = "" if embedder else "Hybrid search: not evaluated (no EMBEDDING_MODEL configured)."
    selected = list(SETS.values()) if args.set == "all" else [SETS[args.set]]

    sections = []
    with tempfile.TemporaryDirectory() as workdir:
        for eval_set in selected:
            try:
                reports, chunks = asyncio.run(evaluate(settings, embedder, Path(workdir) / "hybrid", k, eval_set))
            except LLMError as e:
                print(f"Embedding service failed ({e}); evaluating keyword search only.", file=sys.stderr)
                embedder = None
                note = "Hybrid search: not evaluated (the embedding service failed)."
                reports, chunks = asyncio.run(evaluate(settings, None, Path(workdir) / "keyword", k, eval_set))
            sections.append(render(eval_set, reports, settings, chunks, k, args.markdown))
    print("\n".join(sections) + (f"\n{note}\n" if note else ""))


if __name__ == "__main__":
    main()
