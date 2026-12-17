"""Answer evaluation: the product's own pipeline (search, prompt, language model) on both question sets.

    python -m eval.answers --out results/answers.jsonl                  # every question of both sets
    python -m eval.answers --retrieval hybrid --shard 2/6 --out a.jsonl # one sixth of them, hybrid search

It needs a configured language model (see .env.example), and for --retrieval hybrid an embedding
model too. Each set's sample documents are indexed in a fresh database, then each question goes
through RAGService.ask(), as in the app. Each line of the output is one question: the answer, the
excerpts the model was given, the time it took and the token counts. Grading is separate
(python -m eval.report), so the same answers can be graded again without calling the model.

With hybrid search, the embeddings of the documents and of every question of the shard are computed
before the first answer. Search then reads the question embeddings from that cache, so the embedding
model and the language model are never needed at the same time: a small machine cannot hold both.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path

from app.config import load_settings
from app.llm import LLM, Completion, Embedder, LLMError, build_embedder, build_llm
from app.rag import RAGService
from app.store import Store

from .run import SETS, Item, index_samples, load_dataset

ATTEMPTS = 3  # per question, when the model server fails (the SDK also retries on its own)


class RecordingLLM:
    """Passes calls through to the real model and keeps the last completion, for its token counts."""

    def __init__(self, llm: LLM):
        self._llm = llm
        self.model = llm.model
        self.last: Completion | None = None

    async def complete(self, system: str, user: str) -> Completion:
        self.last = await self._llm.complete(system, user)
        return self.last


class CachedEmbedder:
    """Serves precomputed embeddings; anything else goes to the real embedder."""

    def __init__(self, cache: dict[str, list[float]], embedder: Embedder):
        self._cache = cache
        self._embedder = embedder

    async def embed(self, texts: list[str]) -> list[list[float]]:
        missing = [t for t in texts if t not in self._cache]
        if missing:
            self._cache.update(zip(missing, await self._embedder.embed(missing), strict=True))
        return [self._cache[t] for t in texts]


def all_questions() -> list[tuple[str, int, Item]]:
    """Every question of both sets as (set, number in its file from 1, item)."""
    return [(key, number, item) for key in SETS for number, item in enumerate(load_dataset(SETS[key]), 1)]


def shard(questions: Sequence[tuple[str, int, Item]], index: int, count: int) -> list[tuple[str, int, Item]]:
    """Every count-th question from the index-th (1-based), so shards mix both sets and question types."""
    if not 1 <= index <= count:
        raise ValueError(f"shard {index}/{count} does not exist")
    return list(questions[index - 1 :: count])


def parse_shard(value: str) -> tuple[int, int]:
    index, _, count = value.partition("/")
    return int(index), int(count)


async def answer_all(args: argparse.Namespace, out) -> int:
    settings = load_settings()
    llm = build_llm(settings)
    if llm is None:
        raise SystemExit("No language model is configured; see .env.example.")
    embedder = build_embedder(settings) if args.retrieval == "hybrid" else None
    if args.retrieval == "hybrid" and embedder is None:
        raise SystemExit("--retrieval hybrid needs an embedding model (EMBEDDING_MODEL); see .env.example.")

    selected = shard(all_questions(), *parse_shard(args.shard))
    errors = 0
    with tempfile.TemporaryDirectory() as workdir:
        indexes = {}
        for key in dict.fromkeys(key for key, _, _ in selected):
            store = Store(Path(workdir) / f"{key}.db")
            indexes[key] = (store, await index_samples(store, settings, embedder, SETS[key].samples))
        if embedder is not None:
            questions = list(dict.fromkeys(item.question.strip() for _, _, item in selected))
            embedder = CachedEmbedder(dict(zip(questions, await embedder.embed(questions), strict=True)), embedder)

        recorder = RecordingLLM(llm)
        warm_up = time.perf_counter()
        await llm.complete("Reply with one word.", "Say OK.")  # loads the model; not timed below
        print(f"model ready in {time.perf_counter() - warm_up:.0f}s", file=sys.stderr)

        for key, number, item in selected:
            store, files = indexes[key]
            service = RAGService(store, recorder, embedder, top_k=settings.top_k)
            record = {
                "id": f"{key}-{number:02d}",
                "set": key,
                "number": number,
                "type": item.type,
                "question": item.question,
                "document": item.document,
                "facts": [list(fact) for fact in item.facts],
                "expect": item.expect,
                "forbidden": list(item.forbidden),
                "retrieval": args.retrieval,
                "embedding_model": settings.embedding_model if args.retrieval == "hybrid" else None,
            }
            for attempt in range(1, ATTEMPTS + 1):
                recorder.last = None
                start = time.perf_counter()
                try:
                    answer = await asyncio.wait_for(service.ask(item.question), timeout=args.timeout)
                except TimeoutError:
                    record.update(mode="timeout", answer=None, sources=[], error=f"no answer in {args.timeout}s")
                    break
                except LLMError as e:
                    record.update(mode="error", answer=None, sources=[], error=str(e))
                    if attempt < ATTEMPTS:
                        await asyncio.sleep(10 * attempt)
                    continue
                record.update(
                    mode=answer.mode,
                    answer=answer.answer,
                    sources=[
                        {"index": s.index, "file": files[s.doc_id], "score": round(s.score, 4)} for s in answer.sources
                    ],
                    error=None,
                )
                break
            completion = recorder.last
            record.update(
                model=completion.model if completion else None,
                seconds=round(time.perf_counter() - start, 1),
                input_tokens=completion.input_tokens if completion else None,
                output_tokens=completion.output_tokens if completion else None,
            )
            errors += record["mode"] == "error"
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            print(f"{record['id']} {record['mode']} {record['seconds']}s", file=sys.stderr)
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--retrieval", choices=["keyword", "hybrid"], default="keyword")
    parser.add_argument("--shard", default="1/1", help="which part of the questions to answer, as i/n (default 1/1)")
    parser.add_argument("--timeout", type=float, default=480, help="seconds per answer (default 480)")
    parser.add_argument("--out", type=Path, required=True, help="JSON Lines file to write")
    args = parser.parse_args()
    parse_shard(args.shard)  # fail early on a malformed value

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as out:
        errors = asyncio.run(answer_all(args, out))
    if errors:
        raise SystemExit(f"{errors} question(s) failed: the model server returned errors")


if __name__ == "__main__":
    main()
