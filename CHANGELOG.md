# Changelog

## [1.2.0] - 2026-12-17

Answers are now measured with a real language model, and two weaknesses that this measurement found are fixed.

- **Answer evaluation with a real model:** both question sets go through the app's own pipeline, with `gpt-oss:20b` on Ollama on GitHub's CPU runners. Fixed rules grade the answers: key facts, citations, declined unrelated questions, outside knowledge, the answer's language, time and tokens. In the run of this version, 81 of 88 answers to answerable questions had every key fact, no answer used outside knowledge, and every model answer was in the language of its question. The rules count 19 of 20 unrelated questions as declined; a reading of every answer finds the 20th declined too. Method, every run and limitations: [docs/evaluation.md](https://github.com/M-SadeghSalami/persian-rag-assistant/blob/main/docs/evaluation.md).
- **Hybrid search measured:** with `bge-m3` embeddings, Persian hit@1 rises from 0.82 to 0.95 and MRR from 0.86 to 0.98; English stays at hit@1 0.86. `qwen3-embedding:0.6b` and `embeddinggemma` give the same Persian results.
- **Answer language:** the prompt now names both languages. In the first run, 6 of 51 model answers to English questions were in Persian; in the two runs since, none of 51.
- **Plain-text answers:** the app removes Markdown bold from answers and writes 【1】 citations as [1], which the web page links to their sources. The model had added bold to about 1 answer in 10.
- **Token counts:** the Claude and OpenAI-compatible clients read the prompt and output token counts that the server reports.
- **Fixed:** the retrieval evaluation failed with "Event loop is closed" when it ran hybrid search on both sets with a real embedding server.

## [1.1.0] - 2026-12-17

The assistant is now in English, with Persian as a first-class supported language.

- **English interface:** the web page, the browser demo, the bot's messages, error messages and the n8n message template are in English. Persian questions, answers and sources are still shown right to left.
- **Answer language:** the model's instructions are in English and tell it to answer in the language of the question, so that Persian questions get Persian answers.
- **Sample documents:** `samples/` holds English versions of the two fictional sample documents, used by the demo, the CI checks and the README. The Persian originals moved to `samples/fa/`.
- **English search:** a standard list of English stopwords is removed from questions before search.
- **Two evaluation sets:** a new English set of 27 questions (keyword search: hit@1 0.86, hit@3 1.00 and MRR 0.93) and the Persian set from 1.0.0, now `eval/dataset-fa.json`, with unchanged results (hit@1 0.82, hit@3 0.91 and MRR 0.86).
- **Tests:** English tests for the interface, messages and integrations, Persian normalization and retrieval tests, and a test with English and Persian documents in one library.

## [1.0.0] - 2026-12-17

First release, with a Persian interface.

- **Question answering over Persian documents:**
  - Upload of PDF, DOCX, TXT and MD files
  - Answers with cited sources, from Claude or any OpenAI-compatible model (including Ollama)
  - A search-only mode without a language model
- **Search:**
  - Persian text normalization and BM25 search with SQLite FTS5
  - Optional hybrid search with embeddings
- **Access:** a web page, an API with a key, a Telegram or Bale bot (webhook or long polling), and an outbound webhook for n8n and CRMs.
- **Ready-made n8n workflow:** reports every question to Telegram. CI runs and tests it inside n8n 3.6.6.
- **Retrieval evaluation:** 27 questions about the sample documents. Keyword search results: hit@1 0.82, hit@3 0.91 and MRR 0.86.
- **Deployment:** a Docker image for linux/amd64 and linux/arm64, Docker Compose, and CI with tests, CodeQL and Dependabot.
