# Document Q&A assistant with first-class Persian support (RAG)

[![CI](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/ci.yml)
[![CodeQL](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/codeql.yml/badge.svg)](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/codeql.yml)
[![Release](https://img.shields.io/github/v/release/M-SadeghSalami/persian-rag-assistant)](https://github.com/M-SadeghSalami/persian-rag-assistant/releases)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Upload your organization's documents (PDF, Word, plain text) and ask questions about them. Answers come only from those documents, and each sentence is followed by the number of the passage it came from. The same assistant is available in three ways: a web page, a Telegram or Bale bot, and an API for n8n and CRM integrations.

The interface and the sample documents are in English. Persian is supported as a first-class language: Persian text is normalized for search, the model is told to answer Persian questions in Persian, and a separate Persian question set measures both search and answers.

**[Try the demo in your browser](https://m-sadeghsalami.github.io/persian-rag-assistant/)**. It runs without a server or a language model, in search-only mode over two sample documents. [Details](#browser-demo)

![The assistant's web page](docs/screenshot.png)

*No language model is configured in this screenshot, so the app runs in search mode and shows the most relevant passages from the documents, with their sources. With a model configured, a written answer with citations appears above these sources.*

## Features

- **English and Persian:** English works out of the box. For Persian, search normalizes the Arabic and Persian forms of letters (ي/ی, ك/ک), Persian and Arabic digits, diacritics, the half-space (zero-width non-joiner) and letters scrambled by PDF extraction, so a question typed on an Arabic keyboard still gets an answer. Persian text in questions, answers and sources is shown right to left.
- **BM25 search with SQLite FTS5:** no separate search service needed. If embeddings are configured, **hybrid search** combines both with Reciprocal Rank Fusion.
- **Answers with citations:** the model is told to answer only from the retrieved passages, in the language of the question, to cite the source of each sentence as `[1]`, and to say so when the answer is not in the documents. In the [answer evaluation](#answer-evaluation-with-a-real-model), all 100 answers that `gpt-oss:20b` wrote were in the language of the question.
- **Prompt-injection hardening:** document text goes to the model as data, not as instructions.
- **Your choice of model:**
  - Claude through Anthropic's official SDK, with automatic fallback when the model refuses
  - Any OpenAI-compatible server, such as **Ollama for fully local use**
  - No model at all, in search mode
- **Telegram or Bale bot:** with a webhook or long polling. Polling needs no public address and no HTTPS. Bale is an Iranian messenger whose Bot API follows Telegram's.
- **n8n and CRM integration:** inbound (an API with a key) and outbound (a webhook for every answered question). A [ready-made n8n workflow](#example-workflow-report-each-question-to-telegram) is included, and CI runs and tests it inside n8n.
- **Ready to deploy:** Docker and Docker Compose, runs without root, a healthcheck, and CI on GitHub Actions that runs the tests, then builds and tries the container.

## Architecture

```mermaid
flowchart LR
    U[Web UI] --> API
    T[Telegram / Bale] -->|webhook or polling| API
    N[n8n / CRM] -->|X-API-Key| API
    API[FastAPI] --> R[RAG service]
    R --> S[(SQLite + FTS5<br/>chunks + vectors)]
    R --> E[Embeddings<br/>optional]
    R --> L[Claude or<br/>OpenAI-compatible LLM]
    API -->|question.answered| W[Outbound webhook]
```

1. **Upload:** the text is extracted from the file and cleaned, split into overlapping chunks at sentence boundaries, and indexed in SQLite.
2. **Search:** the question is normalized, and very common words (such as "the" and "is", or «در» and «است» in Persian) are removed. Then BM25, plus vector search if enabled, finds the most relevant chunks.
3. **Answer:** the numbered chunks go to the model, and the answer comes back with its sources.

## Quick start

### Ready-made image

```bash
docker run -d -p 8000:8000 -v rag-data:/srv/data ghcr.io/m-sadeghsalami/persian-rag-assistant:1.2.0
```

The image is built for linux/amd64 and linux/arm64. To configure a language model, also add `--env-file .env`. Each version is published from a tag on GitHub. Before the release is created, the published image is tested with a sample document and a question. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

### Docker, from source

```bash
cp .env.example .env        # put a model key or your Ollama URL in .env (optional)
docker compose up -d --build
```

The web page opens at `http://localhost:8000` and the API documentation at `http://localhost:8000/docs`. To try it, upload the two English sample documents in `samples/`, or their Persian versions in `samples/fa/`.

### Without Docker

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:get_app --factory --reload
```

## Choosing a language model

| Mode | Setting in `.env` |
|---|---|
| Claude | `ANTHROPIC_API_KEY=...` (default model: `claude-opus-5-5`) |
| Claude through a gateway | Also `ANTHROPIC_BASE_URL=...`, and `ANTHROPIC_FALLBACKS=false` if needed |
| Ollama, fully local | `LLM_PROVIDER=openai`, `OPENAI_BASE_URL=http://host.docker.internal:11434/v1`, `OPENAI_API_KEY=ollama`, `LLM_MODEL=gpt-oss:20b` |
| Any OpenAI-compatible server | `LLM_PROVIDER=openai`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `LLM_MODEL` |
| No model | None. Answers come back in search mode |

`gpt-oss:20b` is the model measured in the [answer evaluation](#answer-evaluation-with-a-real-model). It is a 13.8 GB download, and it ran on 4 CPU cores with 15 GB of RAM, without a GPU.

For hybrid search, configure an OpenAI-compatible embedding model. For example, the multilingual `bge-m3` on Ollama covers both English and Persian:

```env
EMBEDDING_MODEL=bge-m3
EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1
EMBEDDING_API_KEY=ollama
```

Every setting is documented in [`.env.example`](.env.example).

## API

```bash
# Upload the two sample documents
curl -F "file=@samples/customer-support-faq.md" http://localhost:8000/api/documents
curl -F "file=@samples/leave-and-remote-work-policy.md" http://localhost:8000/api/documents

# Ask a question
curl -X POST http://localhost:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How many days do I have to return an item?"}'
```

The response looks like this, shortened to the first source (the answer text is written for illustration):

```json
{
  "answer": "You can return an item within 7 days of delivery, as long as it is unused and its packaging is intact [1].",
  "sources": [{"index": 1, "doc_id": 1, "title": "Customer support FAQ", "text": "...", "score": 1.8451}],
  "mode": "llm",
  "model": "claude-opus-5-5"
}
```

| Route | Purpose |
|---|---|
| `GET /api/health` | Server and model status |
| `GET /api/documents` | List documents |
| `POST /api/documents` | Upload a document (`file`, and an optional `title`) |
| `DELETE /api/documents/{id}` | Delete a document |
| `POST /api/ask` | Ask a question: `{"question": "..."}` |
| `POST /telegram/webhook/{secret}` | Receive bot messages |

If `API_KEY` is set, every `/api` route except `health` requires the `X-API-Key` header.

## Telegram or Bale bot

The simplest way is long polling, which needs no public address:

```bash
# in .env:  TELEGRAM_BOT_TOKEN=...   (for Bale: TELEGRAM_API_BASE=https://tapi.bale.ai)
python -m app.telegram_polling
# or with Docker:
docker compose --profile bot up -d
```

For a webhook, set `TELEGRAM_WEBHOOK_SECRET` and register `https://your-domain/telegram/webhook/<SECRET>` with the Bot API's `setWebhook` method.

## n8n and CRM integration

**Inbound:** in n8n, add an HTTP Request node that sends a `POST` to `/api/ask`. Set the `X-API-Key` header and use `{"question": "{{ $json.message }}"}` as the body. You can pass the `answer` and `sources` fields of the response to any next node, for example to send a WhatsApp message or create a CRM record.

**Outbound:** if `OUTBOUND_WEBHOOK_URL` is set, an event like this goes to that URL after every answer. If `OUTBOUND_WEBHOOK_SECRET` is also set, it is sent in the `X-Webhook-Secret` header.

```json
{
  "event": "question.answered",
  "at": "2026-12-17T10:00:00+00:00",
  "channel": "telegram",
  "user": "username",
  "question": "...",
  "answer": "...",
  "mode": "llm",
  "model": "claude-opus-5-5",
  "sources": [{"index": 1, "doc_id": 3, "title": "..."}]
}
```

A failing webhook never breaks the user's answer; the failure is only logged.

### Example workflow: report each question to Telegram

[`n8n/question-answered-to-telegram.json`](n8n/question-answered-to-telegram.json) is a ready-made n8n workflow. It receives the `question.answered` event, checks the `X-Webhook-Secret` header and posts the question, the answer and the sources to a Telegram chat. If the answer to a question is not in the documents, the message is marked with a warning.

1. Import the file into n8n (Import from File).
2. For the **Question answered** node, create a **Header Auth** credential:
   - Name: `X-Webhook-Secret`
   - Value: the app's `OUTBOUND_WEBHOOK_SECRET`

   A request without this header, or with a wrong value, gets a 403.
3. For the **Send to Telegram** node, create a **Telegram API** credential and enter the **Chat ID**. The credential also has a Base URL field that can be set to `https://tapi.bale.ai` for Bale, but that setup is untested.
4. Publish the workflow. Set `OUTBOUND_WEBHOOK_URL` to this webhook's production URL, which ends in `/webhook/question-answered`.

**Tested in CI:**

1. The file is imported into n8n 3.6.6 (the official Docker image) and published with test credentials.
2. The sample event [`n8n/sample-event.json`](n8n/sample-event.json) is sent to it three times: without the header, with a wrong value and with the right value.
3. The first two requests get a 403. Only the third reaches a fake Telegram API, and the text of its message is checked.

A test also checks that the sample event has the same shape as the events the app sends.

## Retrieval evaluation

The [`eval/`](eval/) folder has two sets of hand-written questions. Each set has 27 questions about two sample documents and is indexed on its own:

- **English set** ([`eval/dataset-en.json`](eval/dataset-en.json), over `samples/`): 22 questions whose answers are in the documents (7 use the document's own words, 7 use different words, 4 are short keyword queries and 4 contain numbers), and 5 unrelated questions that should return no results.
- **Persian set** ([`eval/dataset-fa.json`](eval/dataset-fa.json), over `samples/fa/`): 22 questions whose answers are in the documents (7 use the document's own words, 7 use different words, 4 are typed on an Arabic keyboard and 4 use Latin or Arabic digits), and 5 unrelated questions.

Each question names the right document and a phrase that the retrieved chunk must contain.

```bash
python -m eval.run            # both sets
python -m eval.run --set fa   # one set: en or fa
```

Results with the default settings: 900-character chunks with a 150-character overlap, and 5 results per question. The two documents of each set split into 5 chunks. Hybrid search was measured with the multilingual `bge-m3` embedding model on Ollama, in [CI](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/runs/50079117313).

| Metric | English, keyword (BM25) | English, hybrid | Persian, keyword (BM25) | Persian, hybrid |
|---|---|---|---|---|
| hit@1 (the right chunk is the first result) | 0.86 | 0.86 | 0.82 | 0.95 |
| hit@3 | 1.00 | 1.00 | 0.91 | 1.00 |
| MRR | 0.93 | 0.92 | 0.86 | 0.98 |
| Unrelated questions that returned no results | 3 of 5 | 0 of 5 | 3 of 5 | 0 of 5 |

- With only 5 chunks in each set, hit@3 is an easy bar; hit@1 and MRR say more.
- English, keyword search: the 3 questions not ranked first all use different words from the document; each is found at rank 2. Two unrelated questions return results because they share a word with the documents: "How do I make lasagna?" (make) and "What are the opening hours of the central bank?" (hours).
- Persian, keyword search: every question typed on an Arabic keyboard or written with Latin or Arabic digits is found at rank 1, thanks to text normalization. Two questions that use completely different words, such as «ضمانت گوشی» ("phone guarantee") instead of «گارانتی» ("warranty"), are not found, because keyword search needs a shared word. Two unrelated questions share words with the documents and return results, such as «ساعت کاری بانک ملی» ("Bank Melli's opening hours").
- Hybrid search finds both Persian questions that keyword search misses, and ranks all but one Persian question first. In English it does not help: keyword search already finds every question in the top 3, and with `bge-m3` one question drops from rank 2 to rank 3. `qwen3-embedding:0.6b` and `embeddinggemma` give the same Persian results as `bge-m3` and leave the English ranks as keyword search has them. With 5 chunks per set, these sets are too small to tell embedding models apart.
- Vector search always returns the nearest chunks, so with hybrid search every unrelated question reaches the language model, which has to say that the answer is not in the documents. The [answer evaluation](#answer-evaluation-with-a-real-model) measures that.

The keyword search evaluation also runs as a test, which fails if its quality falls clearly below these numbers (the thresholds are about 0.05 under each score). CI also writes the full report of every run to the job summary. Hybrid search needs an embedding server, so the [LLM eval workflow](.github/workflows/llm-eval.yml) measures it.

## Answer evaluation with a real model

The retrieval numbers above stop at search. To measure the answers too, a language model answered both question sets through the app's own pipeline: search, the prompt and the model. Fixed rules then graded each answer against key facts that were written from the documents before any run, with no language model as a judge. `gpt-oss:20b` wrote the answers, on Ollama on GitHub's CPU runners. Version 1.2.0 ([run 50079117313](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/runs/50079117313)):

| | English, keyword (BM25) | English, hybrid | Persian, keyword (BM25) | Persian, hybrid |
|---|---|---|---|---|
| Correct answers (every key fact) | 21/22 | 21/22 | 20/22 | 19/22 |
| Cited the document that holds the answer | 22/22 | 22/22 | 20/22 | 22/22 |
| Unrelated questions declined | 5/5 | 5/5 | 4/5 | 5/5 |
| Unrelated questions answered from outside knowledge | 0/5 | 0/5 | 0/5 | 0/5 |
| Model answers in the question's language | 24/24 | 27/27 | 22/22 | 27/27 |
| Seconds per model answer, median | 56 | 80 | 88 | 111 |

- 81 of the 88 answers to answerable questions (22 for each set and search method) had every key fact. Two misses are Persian questions in other words that keyword search does not find; hybrid search finds them, and the model answered both. The others: two answers to an ambiguous keyword query, two that misspell «میلیون» ("million"), and one that leaves out half of the answer.
- No answer used outside knowledge. Every unrelated question was declined; the rules count 19 of 20, because they miss one Persian wording.
- Every model answer was in the language of its question. In the first run, 6 of 51 answers to English questions came back in Persian, until the prompt named both languages.
- On 4 CPU cores without a GPU, the median answer took 56 to 111 seconds.
- Runs 2 and 3 used the same model and prompt, and the Persian hybrid score moved from 22 to 19 of 22 between them: one run is a rough measure.

The method, all three runs, the answers that the rules and a reader judge differently, and the limits of 27 questions per language are in [docs/evaluation.md](docs/evaluation.md). The raw answers are in [`eval/results/`](eval/results/).

## Browser demo

The [demo](https://m-sadeghsalami.github.io/persian-rag-assistant/) is the app's own web page, running on GitHub Pages without a server:

- The same server code chunks and indexes the two English sample documents. The chunks, and the tokens SQLite FTS5 stored for them, go into a JSON file next to the page.
- Search runs in the browser. [`demo/search.js`](demo/search.js) ports the question normalization and FTS5's `bm25()` ranking to JavaScript.
- A test runs this code with Node on every question of both evaluation sets, over each set's documents, and on some edge cases. The ranking and the scores must match SQLite's own.
- The demo has no language model, and uploading and deleting documents are turned off.

## Tests

```bash
pytest
ruff check .
```

The tests need no keys and no external services. The model, the embeddings and the Telegram API are replaced with fakes. The code that talks to Claude and to OpenAI-compatible servers is also tested against a simulated HTTP server, from building the request to reading the response and handling errors. Search is tested in English, in Persian, and with documents in both languages in one library. CI also does the following:

- Builds the Docker container and tries it with a real question.
- Runs the example workflow inside n8n.
- Scans the Python and JavaScript code with CodeQL.

When the app or the evaluation changes, a separate workflow measures answers and hybrid search with open models on Ollama. See [docs/evaluation.md](docs/evaluation.md).

## Project structure

```text
app/
  main.py              FastAPI: API, web page, bot webhook
  rag.py               Upload, search, prompt building and answering
  store.py             SQLite + FTS5 and vectors
  text.py              Normalization (including Persian), tokenization, chunking
  extract.py           Text extraction from PDF, DOCX, TXT and MD
  llm.py               Claude and OpenAI-compatible models, embeddings
  integrations.py      Telegram/Bale bot and outbound webhook
  telegram_polling.py  Runs the bot with long polling
  static/              Web page (HTML, CSS and JavaScript, no framework)
samples/               Two fictional sample documents in English
  fa/                  The same documents in Persian
eval/                  Evaluation: question sets with labels, search and answer runners, grading
  results/             Raw answers and grades of every real-model run
docs/                  The evaluation write-up, and the screenshot
n8n/                   Example n8n workflow and sample event
demo/                  Browser demo: search in JavaScript and page build
tests/                 Tests
```

## Limitations and next steps

- The web interface is in English only; there is no language switch. Version 1.0.0 had a Persian interface.
- Scanned PDFs have no text layer and need OCR. Some Persian PDFs also scramble the order of letters during extraction.
- Keyword search does not stem words, so "fathers" does not match "father". Hybrid search also finds questions in other words, such as the two Persian ones that keyword search misses, but it needs an embedding model.
- Answers were measured with one open model, `gpt-oss:20b`, on 27 questions per language. Claude, the default model, has not been measured on these sets.
- When search finds nothing, the app replies with a fixed message in English, also to a Persian question.
- Vector search is brute force, which is enough for a few thousand chunks. For more, pgvector or Qdrant is a better fit.
- Each question stands alone; there is no conversation memory.
- One API key covers the whole server; users and organizations are not separated.

## How this was built

This project was written with the help of AI tools (Claude Code). Every part is checked by automated tests, and the full flow, from upload to answer, has been tried on a real running server.

## License

[MIT](LICENSE)
