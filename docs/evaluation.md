# Evaluation with a real model

This page measures the assistant end to end with open models. A language model wrote every answer from the excerpts that search found, and hybrid search ran with real embeddings. The questions are the two [evaluation sets](../README.md#retrieval-evaluation): 27 in English and 27 in Persian. Fixed rules grade the answers; no language model judges another. The models ran on GitHub's CPU runners, served by [Ollama](https://ollama.com).

Three full runs were made while building version 1.2.0, and this page reports all three. The raw answers, the grades and the machine details of every run are in [`eval/results/`](../eval/results/).

## Results

The numbers below are from [run 50079117313](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/runs/50079117313), the code of version 1.2.0 (commit [`c0190a2`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/c0190a2)). `gpt-oss:20b` wrote the answers, and `bge-m3` provided the embeddings for hybrid search. Each question was asked once, with the model's default sampling. The rules that graded this run were last changed before it started.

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

What these numbers show, together with a reading of every answer:

- **Most answers are right.** 81 of the 88 answers to answerable questions (22 for each set and search method) had every key fact. The 7 misses:
  - 2 are search misses. With keyword search, two Persian questions in other words find no excerpt, so the app says that it found nothing, without calling the model. Hybrid search finds both, and the model answered both correctly.
  - 2 are the answers to English question 18, the keyword query "sick leave annual allowance". Its key fact, that sick leave does not reduce the annual leave allowance, is one of two fair readings, and both answers gave the other one: three days a year without a doctor's note.
  - 2 Persian answers misspell «میلیون» ("million") as «ملیون», so the accepted wordings do not match. A reader would accept them.
  - 1 is a real miss: a Persian answer about leave for a new child gives the mother's rule and leaves out the father's ten days.
- **No answer used outside knowledge, and every unrelated question was declined.** The rules count 19 of 20, because one Persian refusal, «… پاسخ نمی‌دهد» ("… does not answer"), is not in their list of wordings. With hybrid search, all 10 unrelated questions reach the model, since vector search always returns the nearest chunks. With keyword search, 6 of them find no excerpt and get the app's fixed message.
- **Every model answer was in the language of its question:** 100 of 100.
- **Every model answer to an answerable question cites an excerpt**, and the cited excerpts include the document that holds the answer whenever search found it.
- **The median answer took 56 to 111 seconds**, depending on the set and the method, on 4 CPU cores without a GPU. Hybrid search always sends 5 excerpts, while keyword search sends only those that share a word with the question, so hybrid prompts are longer: 1,140 and 1,546 tokens on average, against 815 and 1,257. The Persian prompts are longer than the English ones.

### Retrieval: keyword and hybrid search

The retrieval job of the same run measured search alone, before any language model is involved, with three embedding models. The [retrieval evaluation](../README.md#retrieval-evaluation) explains the metrics.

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

- **Persian:** hybrid search ranks 21 of the 22 answerable questions first (keyword search: 18), and it finds the two questions in other words that keyword search misses.
- **English:** hybrid search does not help. Keyword search already has every answerable question in the top 3, and with `bge-m3` one question drops from rank 2 to rank 3.
- The three embedding models give the same Persian results. With 5 chunks per set, these sets cannot tell embedding models apart.
- Runs 2 and 3 measured exactly the same ranks; the embeddings do not change between runs.

### Every full run

| Run | Code | Change before the run | Correct, English (keyword / hybrid) | Correct, Persian (keyword / hybrid) | Model answers in the question's language | Unrelated questions declined | Answers with Markdown bold or 【1】 |
|---|---|---|---|---|---|---|---|
| [50068883372](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/runs/50068883372) | [`2f061ba`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/2f061ba) | First run | 18/22 / 19/22 | 20/22 / 19/22 | 94/100 | 20/20 | 10/100 |
| [50073239888](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/runs/50073239888) | [`bef46e1`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/bef46e1) | The prompt names both answer languages | 21/22 / 22/22 | 20/22 / 22/22 | 100/100 | 20/20 | 11/100 |
| [50079117313](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/runs/50079117313) | [`c0190a2`](https://github.com/M-SadeghSalami/persian-rag-assistant/commit/c0190a2) | Answers as plain text | 21/22 / 21/22 | 20/22 / 19/22 | 100/100 | 19/20 | 0/100 |

All three runs are graded with the same, final rules, so their rows compare. The changes between them:

- **Answer language.** In the first run, `gpt-oss:20b` wrote 6 answers to English questions in Persian: 4 of 24 model answers with keyword search and 2 of 27 with hybrid search. The prompt said "Answer in the language of the question: a question in Persian gets an answer in Persian". It named only Persian, which seems to have pulled the model toward it. The prompt now names both languages and says to keep the question's language when the excerpts are in another one. In the next two runs, all 200 model answers were in the language of their question.
- **Plain text.** The prompt asks for plain text, but the model added Markdown bold to 9 and 10 of 100 answers in the first two runs, and wrote one citation as 【1】 in each. The web page and the bot show answers as plain text, so readers saw the asterisks. Since the third run, the app removes bold and writes 【1】 as [1] before it returns an answer, so that count is 0 by construction.
- **Grading.** The rules were changed twice after reading answers. After the first run, more refusal wordings were added, in English and Persian, because three Persian refusals of unrelated questions had been counted as answers. After the second run, Markdown emphasis is removed before matching (the bold in "does **not** cover" had hidden the accepted wording "does not cover"), and "I don't have that information" became a refusal. The third run showed one more refusal wording that the rules miss; it was left out on purpose, so that the run of the release is graded by rules that never saw its answers. The key facts were never changed after a run. The reports that CI wrote with the earlier rules are in each run's artifacts, for as long as GitHub keeps them.
- **Run-to-run variation.** Runs 2 and 3 use the same model and the same prompt; the third only cleans up the formatting of the answers, which the rules ignore. Between them, the Persian hybrid score went from 22 to 19 of 22, and the English hybrid score from 22 to 21. With one answer per question, a single run is a rough measure.

## Method

### What was run

- **The app's own pipeline.** [`eval/answers.py`](../eval/answers.py) indexes each set's two sample documents in a fresh database and sends every question through `RAGService.ask()`, the code behind `/api/ask` and the bot. That covers search, the prompt in [`app/rag.py`](../app/rag.py), and the model call through the OpenAI-compatible client in [`app/llm.py`](../app/llm.py). Nothing is mocked.
- **Models.** Answers: `gpt-oss:20b`, an open-weight model from OpenAI, quantized to MXFP4 (a 13.8 GB download). Embeddings for hybrid search: `bge-m3`. The retrieval comparison adds `qwen3-embedding:0.6b` and `embeddinggemma`. Ollama 0.40.23 served them in Docker, with a 16,384-token context and one model in memory at a time. The app sends no sampling settings, so Ollama's defaults for each model apply, as they would for a user. The model digests are in each run's `meta-*.json` files: `gpt-oss:20b` `f38aa0c53da5`, `bge-m3` `790764642607`, `qwen3-embedding:0.6b` `ac6da0dfba84` and `embeddinggemma` `85462619ee72`.
- **Machines.** GitHub-hosted `ubuntu-latest` runners: 4 vCPUs, 15 GB of RAM, no GPU. GitHub assigns a different processor to each job, so times vary between jobs. These runs got AMD EPYC 7763, 9V45 and 9V74, and Intel Xeon 6973P-C, 6975P-C, Platinum 8370C and Platinum 8573C.
- **Shards.** Each retrieval method's 54 questions are split over 6 jobs that run in parallel, and each job took between 8 and 22 minutes in these runs. A last job grades the answers with [`eval/report.py`](../eval/report.py) and writes the tables to the run's summary page. The workflow is [`.github/workflows/llm-eval.yml`](../.github/workflows/llm-eval.yml).
- **Two retrieval methods for the answers.** Keyword search (BM25, the default) and hybrid search (BM25 and `bge-m3` vectors, fused with reciprocal rank fusion). With hybrid search, the document and question embeddings are computed before the first answer, so the 13.8 GB language model and the embedding model never need memory at the same time.

### Questions and labels

The two question sets of the [retrieval evaluation](../README.md#retrieval-evaluation), 27 questions each, over the two fictional sample documents of each language:

- 22 questions whose answer is in the documents: 7 in the documents' own words, 7 in other words, 4 short keyword queries (English) or questions typed on an Arabic keyboard (Persian), and 4 with numbers in them.
- 5 unrelated questions, such as the capital of France, which the assistant should decline.

Each answerable question lists the **key facts** that a correct answer must contain, with accepted wordings. For example, the warranty question needs "18 months", written as `18-month`, `18 month`, `eighteen month` or `1.5 year`. The facts were written from the sample documents before any model run, and a test checks that every fact appears in its document. Yes/no questions also record the expected verdict. Each unrelated question can list words that only an answer from outside knowledge would contain, such as "Paris"; a test checks that none of them appears in the documents.

### How answers are graded

The grading is deterministic: plain string rules in [`eval/grade.py`](../eval/grade.py), with no language model judging another. Anyone can grade the raw answers in [`eval/results/`](../eval/results/) again.

- **Correct:** every key fact appears in the answer, after the same normalization as search. Persian and Arabic digits become Latin digits, Arabic letters become Persian ones, and citation markers and Markdown emphasis are removed. A number must not be part of a longer number: `9` does not match `19` or `9.5`. A yes/no answer that opens with the opposite verdict is wrong.
- **Cited the right document:** one of the excerpt numbers in square brackets points to the document that holds the answer. Each set has only two documents, so this is a coarse check.
- **Declined:** the answer says that the documents do not hold the answer, in one of a list of English and Persian wordings. For an answerable question, a refusal counts only when no key fact is in the answer. When search finds nothing, the app itself answers with a fixed "nothing found" message without calling the model; that counts as declining.
- **Outside knowledge:** an unrelated question's answer contains one of its marker words.
- **Language:** the share of Arabic-script letters decides whether an answer is Persian or English. Only the model's answers count; the app's fixed messages are in English.
- **Time and tokens:** the wall time of `ask()` for each question, and the token counts that the server reports. Output tokens include the reasoning that `gpt-oss` writes before each answer.

### Reading the answers

Claude Code, which built this evaluation, also read all 324 answers and compared each with the sample documents. This reading changes no number on this page; it shows where the rules and a reader disagree.

Where the rules and the reading differ, in the three runs:

- **Graded wrong, though a reader would accept it.**
  - «ملیون» for «میلیون» ("million"): Persian questions 10 and 19 with hybrid search, in runs 1 and 3.
  - Run 1, English question 19 with keyword search: "Yes, shipping is free on a $200 order【1】." The verdict is right, but the answer does not give the $150 threshold that the key fact asks for.
- **An ambiguous question.** English question 18, "sick leave annual allowance", got the yearly sick-leave allowance as its answer five times: in run 1 with both methods (the keyword answer in Persian), in run 2 with keyword search, and in run 3 with both methods. That is a fair reading of the query that its key fact does not accept.
- **Counted as declining, though it did not.** Run 1, English question 16 with hybrid search: an answer in Persian that starts with a garbled word and says that liquid damage is not covered. Its wording «در دسترس نیست» ("is not available") made it a refusal. Being in Persian, it is not correct either way.
- **Counted as answering, though it declined.** Run 3, Persian question 26 with keyword search: «متن مستندات حاضر درباره بهترین زبان برنامه‌نویسی برای شروع پاسخ نمی‌دهد» ("The documents do not answer what the best programming language for beginners is").
- **Half an answer.** Persian question 11 with hybrid search. In run 1 the answer says that the number of days for mothers is not in the documents, which is true, but leaves out the father's ten days, and it counts as declining. In run 3 it gives the mother's rule only, and it counts as wrong.
- **Details without support, which the rules cannot see.**
  - English question 8, "If my phone breaks, how long am I covered?": three answers say 18 months "from the date of purchase" (runs 1 and 2 with keyword search, run 3 with hybrid search), a start date that the documents do not give. All three keyword answers to this question also leave out that the warranty does not cover physical damage or drops; all three hybrid answers say so.
  - Run 3, Persian question 11 with keyword search: the father's ten days are called «مرخصی استحقاقی» (annual leave), while the policy lists them as special leave.
- **Language.** In run 1, an answer in the wrong language still counts as correct when its key facts are digits, such as English question 4 answered in Persian. The row "Correct, and in the question's language" does not have this gap. A few Persian answers have small grammar slips, such as «به کار نرومید», that do not change the meaning.

Every other grade, the reading agreed with.

## Limitations

- **A small sample.** 27 questions per language, 22 of them answerable, over two short documents that split into 5 chunks per set. Each question was asked once per run. Between runs 2 and 3, with the same model and prompt, one score moved by 3 answers out of 22, so differences of that size between runs or methods mean little.
- **One model, on a CPU.** Only `gpt-oss:20b` wrote answers. The app's default model, Claude, was not measured here. The times are for 4 CPU cores without a GPU, one question at a time, and include the model's reasoning; they say nothing about the app's speed on other hardware.
- **String rules.** They can miss a correct answer in an unexpected wording, and they cannot see a detail that an answer adds without support from the documents. The reading above covers these runs only.
- **The fixed "nothing found" message is in English**, for Persian questions too, because the interface is English. With keyword search, it answered 3 of 5 unrelated questions in each set and 2 Persian paraphrases that keyword search does not find.
- **Hybrid search sends every unrelated question to the model**, because vector search always returns the nearest chunks. Declining then depends on the model alone.

## Running it again

On GitHub, the [LLM eval workflow](../.github/workflows/llm-eval.yml) runs on every push to `main` that changes `app/` or `eval/`. It can also be started from the Actions tab (**LLM eval**, **Run workflow**) with another chat model or other embedding models. A run takes about 20 minutes, and its summary page shows the tables.

On your own machine, with [Ollama](https://ollama.com) running:

```bash
ollama pull gpt-oss:20b
ollama pull bge-m3
export LLM_PROVIDER=openai OPENAI_BASE_URL=http://localhost:11434/v1 OPENAI_API_KEY=ollama LLM_MODEL=gpt-oss:20b
python -m eval.answers --retrieval keyword --out results/answers-keyword.jsonl

export EMBEDDING_MODEL=bge-m3 EMBEDDING_BASE_URL=http://localhost:11434/v1 EMBEDDING_API_KEY=ollama
python -m eval.answers --retrieval hybrid --out results/answers-hybrid.jsonl
python -m eval.run --markdown        # keyword and hybrid search alone

python -m eval.report results --details results/details.md
```
