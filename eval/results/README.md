# Evaluation results

Raw results of the [LLM eval workflow](../../.github/workflows/llm-eval.yml), one folder per full run, named after the GitHub Actions run. The method and the discussion of the results: [docs/evaluation.md](../../docs/evaluation.md).

| Folder | Code | What changed before the run |
|---|---|---|
| [`run-50068883372`](run-50068883372/) | [`2f061ba`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/2f061ba) | First run. Answers only: its retrieval job failed on a bug in `eval/run.py`, since fixed. |
| [`run-50073239888`](run-50073239888/) | [`bef46e1`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/bef46e1) | The prompt names both answer languages. |
| [`run-50079117313`](run-50079117313/) | [`c0190a2`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/c0190a2) | Answers come back as plain text. This is the code of version 1.2.0. |

Each folder holds:

- `answers-<retrieval>-<shard>.jsonl`: one line per question, with the answer, the excerpts the model was given, the time it took and the token counts;
- `retrieval-<embedding model>.json`: keyword and hybrid search scores, and the rank of every question;
- `meta-*.json`: each job's CPU, memory, Ollama version and model digests;
- `summary.md`, `summary.json` and `details.md`: the grades, written by `eval/report.py`.

Every folder is graded with the current rules in `eval/grade.py`. The rules changed twice after a run, as [docs/evaluation.md](../../docs/evaluation.md#every-full-run) explains; the reports that CI wrote with the earlier rules are in each run's artifacts, for as long as GitHub keeps them. To grade a run again:

```bash
python -m eval.report eval/results/run-50079117313 --details details.md
```
