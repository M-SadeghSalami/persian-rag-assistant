## Answers

Language model: gpt-oss:20b. Every question goes through the app's own pipeline: search, prompt, model. Grading is deterministic (eval/grade.py).

### English set

| | keyword search (BM25) | hybrid search (bge-m3) |
|---|---|---|
| Correct answers (every key fact) | 18/22 (82%) | 19/22 (86%) |
| Correct, and in the question's language | 17/22 (77%) | 19/22 (86%) |
| Key facts found | 21/25 (84%) | 22/25 (88%) |
| Cited the document that holds the answer | 22/22 (100%) | 22/22 (100%) |
| Said the answer was not in the documents, although it was | 0/22 | 1/22 |
| Unrelated questions declined | 5/5 | 5/5 |
| Unrelated questions answered from outside knowledge | 0/5 | 0/5 |
| Model answers in the question's language | 20/24 (83%) | 25/27 (93%) |
| Model answers to these questions with a citation | 22/22 (100%) | 22/22 (100%) |
| Model answers with Markdown bold or 【1】 citations | 5/24 (21%) | 2/27 (7%) |
| Fixed "nothing found" messages (no model call) | 3 | 0 |
| Timeouts / errors | 0 / 0 | 0 / 0 |
| Seconds per model answer, median / 95th percentile | 54.9 / 86.8 | 68.1 / 91.6 |
| Tokens per model answer, prompt / output (mean) | 795 / 162 | 1120 / 165 |

### Persian set

| | keyword search (BM25) | hybrid search (bge-m3) |
|---|---|---|
| Correct answers (every key fact) | 20/22 (91%) | 19/22 (86%) |
| Correct, and in the question's language | 20/22 (91%) | 19/22 (86%) |
| Key facts found | 23/25 (92%) | 21/25 (84%) |
| Cited the document that holds the answer | 20/22 (91%) | 22/22 (100%) |
| Said the answer was not in the documents, although it was | 2/22 | 1/22 |
| Unrelated questions declined | 5/5 | 5/5 |
| Unrelated questions answered from outside knowledge | 0/5 | 0/5 |
| Model answers in the question's language | 22/22 (100%) | 27/27 (100%) |
| Model answers to these questions with a citation | 20/20 (100%) | 22/22 (100%) |
| Model answers with Markdown bold or 【1】 citations | 1/22 (5%) | 2/27 (7%) |
| Fixed "nothing found" messages (no model call) | 5 | 0 |
| Timeouts / errors | 0 / 0 | 0 / 0 |
| Seconds per model answer, median / 95th percentile | 77.0 / 132.0 | 97.4 / 124.1 |
| Tokens per model answer, prompt / output (mean) | 1237 / 195 | 1526 / 186 |

## Machines

- answers, hybrid search, shard 1: Intel(R) Xeon(R) 6975P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 2: AMD EPYC 9V45 96-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 3: Intel(R) Xeon(R) 6975P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 4: Intel(R) Xeon(R) 6975P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 5: AMD EPYC 9V74 80-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 6: Intel(R) Xeon(R) 6973P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, keyword search, shard 1: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 2: AMD EPYC 9V45 96-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 3: AMD EPYC 7763 64-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 4: AMD EPYC 9V74 80-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 5: AMD EPYC 9V45 96-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 6: Intel(R) Xeon(R) 6973P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)

