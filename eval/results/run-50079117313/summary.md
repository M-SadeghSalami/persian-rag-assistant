## Answers

Language model: gpt-oss:20b. Every question goes through the app's own pipeline: search, prompt, model. Grading is deterministic (eval/grade.py).

### English set

| | keyword search (BM25) | hybrid search (bge-m3) |
|---|---|---|
| Correct answers (every key fact) | 21/22 (95%) | 21/22 (95%) |
| Correct, and in the question's language | 21/22 (95%) | 21/22 (95%) |
| Key facts found | 24/25 (96%) | 24/25 (96%) |
| Cited the document that holds the answer | 22/22 (100%) | 22/22 (100%) |
| Said the answer was not in the documents, although it was | 0/22 | 0/22 |
| Unrelated questions declined | 5/5 | 5/5 |
| Unrelated questions answered from outside knowledge | 0/5 | 0/5 |
| Model answers in the question's language | 24/24 (100%) | 27/27 (100%) |
| Model answers to these questions with a citation | 22/22 (100%) | 22/22 (100%) |
| Model answers with Markdown bold or 【1】 citations | 0/24 (0%) | 0/27 (0%) |
| Fixed "nothing found" messages (no model call) | 3 | 0 |
| Timeouts / errors | 0 / 0 | 0 / 0 |
| Seconds per model answer, median / 95th percentile | 55.6 / 74.8 | 80.0 / 101.2 |
| Tokens per model answer, prompt / output (mean) | 815 / 136 | 1140 / 131 |

### Persian set

| | keyword search (BM25) | hybrid search (bge-m3) |
|---|---|---|
| Correct answers (every key fact) | 20/22 (91%) | 19/22 (86%) |
| Correct, and in the question's language | 20/22 (91%) | 19/22 (86%) |
| Key facts found | 23/25 (92%) | 22/25 (88%) |
| Cited the document that holds the answer | 20/22 (91%) | 22/22 (100%) |
| Said the answer was not in the documents, although it was | 2/22 | 0/22 |
| Unrelated questions declined | 4/5 | 5/5 |
| Unrelated questions answered from outside knowledge | 0/5 | 0/5 |
| Model answers in the question's language | 22/22 (100%) | 27/27 (100%) |
| Model answers to these questions with a citation | 20/20 (100%) | 22/22 (100%) |
| Model answers with Markdown bold or 【1】 citations | 0/22 (0%) | 0/27 (0%) |
| Fixed "nothing found" messages (no model call) | 5 | 0 |
| Timeouts / errors | 0 / 0 | 0 / 0 |
| Seconds per model answer, median / 95th percentile | 87.8 / 139.9 | 110.8 / 151.8 |
| Tokens per model answer, prompt / output (mean) | 1257 / 214 | 1546 / 191 |

## Retrieval

| Set | Method | hit@1 | hit@3 | MRR | Unrelated questions with no results |
|---|---|---|---|---|---|
| English | keyword search (BM25) | 0.86 | 1.00 | 0.93 | 3/5 |
| English | hybrid, bge-m3 | 0.86 | 1.00 | 0.92 | 0/5 |
| English | hybrid, embeddinggemma | 0.86 | 1.00 | 0.93 | 0/5 |
| English | hybrid, qwen3-embedding:0.6b | 0.86 | 1.00 | 0.93 | 0/5 |
| Persian | keyword search (BM25) | 0.82 | 0.91 | 0.86 | 3/5 |
| Persian | hybrid, bge-m3 | 0.95 | 1.00 | 0.98 | 0/5 |
| Persian | hybrid, embeddinggemma | 0.95 | 1.00 | 0.98 | 0/5 |
| Persian | hybrid, qwen3-embedding:0.6b | 0.95 | 1.00 | 0.98 | 0/5 |

## Machines

- answers, hybrid search, shard 1: INTEL(R) XEON(R) PLATINUM 8573C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 2: Intel(R) Xeon(R) 6975P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 3: AMD EPYC 7763 64-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 4: AMD EPYC 7763 64-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 5: INTEL(R) XEON(R) PLATINUM 8573C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, hybrid search, shard 6: AMD EPYC 9V45 96-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5), bge-m3:latest (790764642607)
- answers, keyword search, shard 1: AMD EPYC 9V74 80-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 2: AMD EPYC 9V74 80-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 3: Intel(R) Xeon(R) 6975P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 4: Intel(R) Xeon(R) 6975P-C, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 5: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- answers, keyword search, shard 6: AMD EPYC 9V74 80-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; gpt-oss:20b (f38aa0c53da5)
- retrieval: AMD EPYC 9V45 96-Core Processor, 4 cores, 15 GB RAM; Ollama 0.40.23; embeddinggemma:latest (85462619ee72), qwen3-embedding:0.6b (ac6da0dfba84), bge-m3:latest (790764642607)

