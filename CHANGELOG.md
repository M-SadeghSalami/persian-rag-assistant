# Changelog

## [1.1.0] - 2026-12-17

The assistant is now in English, with Persian as a first-class supported language.

- **English interface:** the web page, the browser demo, the bot's messages, error messages and the n8n message template are in English. Persian questions, answers and sources are still shown right to left.
- **Answer language:** the model's instructions are in English, and it is told to answer in the language of the question, so Persian questions are answered in Persian.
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
