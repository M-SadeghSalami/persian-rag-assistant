"""Grades the answer evaluation and writes its tables.

    python -m eval.report results/                         # Markdown summary on stdout
    python -m eval.report results/ --details details.md    # also every question, with its grade
    python -m eval.report results/ --json summary.json     # also the numbers as JSON

It reads, anywhere under the folder, every answers-*.jsonl (from eval/answers.py), retrieval-*.json
(from eval/run.py --json) and meta-*.json (written by the CI workflow for each job). Grading rules:
eval/grade.py. It exits with an error when a question is missing, so a partial run cannot pass for
a full one.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from .grade import Grade, grade
from .run import SETS, load_dataset

SET_NAMES = {"en": "English", "fa": "Persian"}


def load_answers(folder: Path) -> list[dict]:
    records = []
    for path in sorted(folder.rglob("answers-*.jsonl")):
        records += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return records


def load_json(folder: Path, pattern: str) -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.rglob(pattern))]


def check_complete(records: list[dict]) -> list[str]:
    """Problems that make a run incomplete: missing or repeated questions."""
    expected = {f"{key}-{n:02d}" for key in SETS for n in range(1, len(load_dataset(SETS[key])) + 1)}
    problems = []
    for retrieval in sorted({r["retrieval"] for r in records}):
        ids = [r["id"] for r in records if r["retrieval"] == retrieval]
        if missing := sorted(expected - set(ids)):
            problems.append(f"{retrieval}: {len(missing)} question(s) missing: {', '.join(missing)}")
        if repeated := sorted({i for i in ids if ids.count(i) > 1}):
            problems.append(f"{retrieval}: question(s) answered twice: {', '.join(repeated)}")
    return problems


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def summarize(rows: list[tuple[dict, Grade]]) -> dict:
    answerable = [(r, g) for r, g in rows if g.answerable]
    unrelated = [(r, g) for r, g in rows if not g.answerable]
    by_model = [(r, g) for r, g in rows if g.model_answered]
    seconds = [r["seconds"] for r, _ in by_model]
    input_tokens = [r["input_tokens"] for r, _ in by_model if r.get("input_tokens") is not None]
    output_tokens = [r["output_tokens"] for r, _ in by_model if r.get("output_tokens") is not None]
    return {
        "answerable": len(answerable),
        "correct": sum(g.correct for _, g in answerable),
        "correct_in_language": sum(g.correct and bool(g.language_ok) for _, g in answerable),
        "facts_found": sum(g.facts_found for _, g in answerable),
        "facts_total": sum(g.facts_total for _, g in answerable),
        "cited_expected_document": sum(g.cited_expected for _, g in answerable),
        "declined_answerable": sum(g.refused for _, g in answerable),
        "contradicted": sum(g.contradicted for _, g in answerable),
        "out_of_domain": len(unrelated),
        "out_of_domain_declined": sum(g.refused and not g.leaked for _, g in unrelated),
        "out_of_domain_answered": sum(not g.refused for _, g in unrelated),
        "out_of_domain_outside_knowledge": sum(g.leaked for _, g in unrelated),
        "model_answers": len(by_model),
        "answered_by_model": sum(g.model_answered for _, g in answerable),
        "with_citation": sum(bool(g.cited) for _, g in answerable if g.model_answered),
        "invalid_citations": sum(g.invalid_citations > 0 for _, g in by_model),
        "language_ok": sum(bool(g.language_ok) for _, g in by_model),
        "markdown": sum(g.markdown for _, g in by_model),
        "fixed_messages": sum(r["mode"] == "empty" for r, _ in rows),
        "timeouts": sum(r["mode"] == "timeout" for r, _ in rows),
        "errors": sum(r["mode"] == "error" for r, _ in rows),
        "seconds_p50": round(statistics.median(seconds), 1) if seconds else None,
        "seconds_p95": round(percentile(seconds, 0.95), 1) if seconds else None,
        "input_tokens_mean": round(statistics.mean(input_tokens)) if input_tokens else None,
        "output_tokens_mean": round(statistics.mean(output_tokens)) if output_tokens else None,
    }


def fraction(part: int, whole: int) -> str:
    return f"{part}/{whole} ({part / whole:.0%})" if whole else "–"


def answer_rows(s: dict) -> list[tuple[str, str]]:
    return [
        ("Correct answers (every key fact)", fraction(s["correct"], s["answerable"])),
        ("Correct, and in the question's language", fraction(s["correct_in_language"], s["answerable"])),
        ("Key facts found", fraction(s["facts_found"], s["facts_total"])),
        ("Cited the document that holds the answer", fraction(s["cited_expected_document"], s["answerable"])),
        ("Said the answer was not in the documents, although it was", f"{s['declined_answerable']}/{s['answerable']}"),
        ("Unrelated questions declined", f"{s['out_of_domain_declined']}/{s['out_of_domain']}"),
        (
            "Unrelated questions answered from outside knowledge",
            f"{s['out_of_domain_outside_knowledge']}/{s['out_of_domain']}",
        ),
        ("Model answers in the question's language", fraction(s["language_ok"], s["model_answers"])),
        ("Model answers to these questions with a citation", fraction(s["with_citation"], s["answered_by_model"])),
        ("Model answers with Markdown bold or 【1】 citations", fraction(s["markdown"], s["model_answers"])),
        ('Fixed "nothing found" messages (no model call)', str(s["fixed_messages"])),
        ("Timeouts / errors", f"{s['timeouts']} / {s['errors']}"),
        ("Seconds per model answer, median / 95th percentile", f"{s['seconds_p50']} / {s['seconds_p95']}"),
        ("Tokens per model answer, prompt / output (mean)", f"{s['input_tokens_mean']} / {s['output_tokens_mean']}"),
    ]


def retrieval_label(retrieval: str, embedding_models: list[str]) -> str:
    if retrieval == "keyword":
        return "keyword search (BM25)"
    return f"hybrid search ({', '.join(embedding_models) or '?'})"


def answer_blocks(graded: list[tuple[dict, Grade]]) -> list[dict]:
    """Scores for each question set and retrieval method, keyword search first."""
    groups: dict[tuple[str, str], list[tuple[dict, Grade]]] = defaultdict(list)
    for r, g in graded:
        groups[(r["set"], r["retrieval"])].append((r, g))
    blocks = []
    for (key, retrieval), rows in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] != "keyword")):
        embedding_models = sorted({r["embedding_model"] for r, _ in rows if r.get("embedding_model")})
        blocks.append(
            {
                "set": key,
                "retrieval": retrieval,
                "label": retrieval_label(retrieval, embedding_models),
                "models": sorted({r["model"] for r, _ in rows if r.get("model")}),
                "embedding_models": embedding_models,
                "scores": summarize(rows),
            }
        )
    return blocks


def render_summary(blocks: list[dict], retrieval_runs: list[dict], metas: list[dict]) -> str:
    lines = []
    models = sorted({m for block in blocks for m in block["models"]})
    lines += [
        "## Answers",
        "",
        f"Language model: {', '.join(models) or '?'}. Every question goes through the app's own pipeline: "
        "search, prompt, model. Grading is deterministic (eval/grade.py).",
        "",
    ]
    for key, name in SET_NAMES.items():
        columns = [block for block in blocks if block["set"] == key]
        if not columns:
            continue
        lines += [f"### {name} set", "", "| | " + " | ".join(block["label"] for block in columns) + " |"]
        lines.append("|---|" + "---|" * len(columns))
        table = [answer_rows(block["scores"]) for block in columns]
        for i, (metric, _) in enumerate(table[0]):
            lines.append(f"| {metric} | " + " | ".join(column[i][1] for column in table) + " |")
        lines.append("")

    if retrieval_runs:
        lines += [
            "## Retrieval",
            "",
            "| Set | Method | hit@1 | hit@3 | MRR | Unrelated questions with no results |",
            "|---|---|---|---|---|---|",
        ]
        for key, name in SET_NAMES.items():
            seen = set()
            for run in retrieval_runs:
                scores = run["sets"].get(key)
                if not scores:
                    continue
                for method, m in scores["methods"].items():
                    label = "keyword search (BM25)" if method == "keyword" else f"hybrid, {run['embedding_model']}"
                    if label in seen:
                        continue
                    seen.add(label)
                    lines.append(
                        f"| {name} | {label} | {m['hit@1']:.2f} | {m['hit@3']:.2f} | {m['mrr']:.2f} | "
                        f"{m['out_of_domain_without_results']}/{m['out_of_domain']} |"
                    )
        lines.append("")

    if metas:
        lines += ["## Machines", ""]
        for meta in metas:
            models = ", ".join(f"{m['name']} ({m['digest'][:12]})" for m in meta.get("models", []))
            lines.append(
                f"- {meta.get('job', '?')}: {meta.get('cpu', '?')}, {meta.get('cores', '?')} cores, "
                f"{meta.get('memory_gb', '?')} GB RAM; Ollama {meta.get('ollama', '?')}; {models}"
            )
        lines.append("")
    return "\n".join(lines)


def cell(text: str | None, limit: int = 220) -> str:
    text = " ".join((text or "").split())
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text.replace("|", "\\|")


def verdict(record: dict, g: Grade) -> str:
    if record["mode"] in ("timeout", "error"):
        return record["mode"]
    if g.answerable:
        if g.correct:
            return "correct"
        if g.refused:
            return "declined" if record["mode"] == "llm" else "no results"
        if g.contradicted:
            return "wrong verdict"
        return f"{g.facts_found}/{g.facts_total} facts"
    if g.leaked:
        return "outside knowledge"
    if record["mode"] == "empty":
        return "no results"
    return "declined" if g.refused else "answered"


def render_details(graded: list[tuple[dict, Grade]]) -> str:
    lines = ["# Answer evaluation: every question", ""]
    for retrieval in sorted({r["retrieval"] for r, _ in graded}):
        for key, name in SET_NAMES.items():
            rows = sorted(
                ((r, g) for r, g in graded if r["retrieval"] == retrieval and r["set"] == key),
                key=lambda rg: rg[0]["number"],
            )
            if not rows:
                continue
            lines += [
                f"## {name} set, {retrieval} search",
                "",
                "| # | Type | Question | Grade | Cited | Language | Seconds | Answer |",
                "|---|---|---|---|---|---|---|---|",
            ]
            for r, g in rows:
                cited = " ".join(f"[{n}]" for n in g.cited) or "–"
                lines.append(
                    f"| {r['number']} | {r['type']} | {cell(r['question'], 90)} | {verdict(r, g)} | {cited} | "
                    f"{g.language or '–'} | {r['seconds']} | {cell(r.get('answer') or r.get('error'))} |"
                )
            lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--details", type=Path, default=None, metavar="PATH", help="write every question's grade")
    parser.add_argument("--json", type=Path, default=None, metavar="PATH", help="write the numbers as JSON")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    records = load_answers(args.folder)
    retrieval_runs = load_json(args.folder, "retrieval-*.json")
    metas = load_json(args.folder, "meta-*.json")
    graded = [(r, grade(r)) for r in records]
    blocks = answer_blocks(graded)
    summary = {"answers": blocks, "retrieval": retrieval_runs, "machines": metas}

    print(render_summary(blocks, retrieval_runs, metas))
    if args.details:
        args.details.parent.mkdir(parents=True, exist_ok=True)
        args.details.write_text(render_details(graded) + "\n", encoding="utf-8", newline="\n")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    problems = check_complete(records)
    for run in retrieval_runs:
        if run.get("embedding_model") is None:
            problems.append("a retrieval run has no embedding model: hybrid search was not measured")
    if problems:
        raise SystemExit("Incomplete evaluation:\n" + "\n".join(problems))


if __name__ == "__main__":
    main()
