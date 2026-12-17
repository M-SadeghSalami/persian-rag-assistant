# Changelog

## [1.0.0] - 2026-12-17

First release.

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
