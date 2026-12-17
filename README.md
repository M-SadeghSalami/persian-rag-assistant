# دستیار پرسش‌وپاسخ روی اسناد فارسی (RAG)

[![CI](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/ci.yml)
[![CodeQL](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/codeql.yml/badge.svg)](https://github.com/M-SadeghSalami/persian-rag-assistant/actions/workflows/codeql.yml)
[![Release](https://img.shields.io/github/v/release/M-SadeghSalami/persian-rag-assistant)](https://github.com/M-SadeghSalami/persian-rag-assistant/releases)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

اسناد سازمان را (PDF، Word، متن) بارگذاری کنید و درباره‌شان سؤال بپرسید. جواب فقط از روی همین اسناد ساخته می‌شود و کنار هر جمله، شماره‌ی بخشی از سند که جواب از آن آمده نوشته می‌شود. همین دستیار از سه راه در دسترس است: صفحه‌ی وب، ربات تلگرام یا بله، و API برای اتصال به n8n و CRM.

**[نسخه‌ی نمایشی را در مرورگر امتحان کنید](https://m-sadeghsalami.github.io/persian-rag-assistant/)**. این نسخه بدون سرور و بدون مدل زبانی، در حالت فقط جست‌وجو روی دو سند نمونه کار می‌کند. [جزئیات](#نسخه‌ی-نمایشی-در-مرورگر)

![صفحه‌ی وب دستیار](docs/screenshot.png)

*در این تصویر هیچ مدل زبانی تنظیم نشده و برنامه در «حالت جست‌وجو» مرتبط‌ترین بخش‌های اسناد را با منبع نشان می‌دهد. با تنظیم یک مدل، بالای همین منابع جواب نوشته‌شده با ارجاع می‌آید.*

## ویژگی‌ها

- **فارسیِ درست:** نرمال‌سازی «ي/ی» و «ك/ک»، ارقام فارسی و عربی، اعراب، نیم‌فاصله و حروف به‌هم‌ریخته‌ی PDF. سؤالی که با کیبورد عربی تایپ شده هم جواب می‌گیرد.
- **جست‌وجوی BM25 با SQLite FTS5:** بدون نیاز به سرویس جداگانه. اگر embedding تنظیم شود، **جست‌وجوی ترکیبی** با Reciprocal Rank Fusion انجام می‌شود.
- **پاسخ با ارجاع:** مدل فقط از بخش‌های پیداشده جواب می‌دهد، منبع هر جمله را با `[1]` می‌نویسد و اگر جواب در اسناد نباشد، همین را می‌گوید.
- **مقاوم در برابر prompt injection:** متن اسناد به مدل به‌عنوان «داده» داده می‌شود، نه دستور.
- **انتخاب آزاد مدل:**
  - Claude از طریق SDK رسمی Anthropic، با fallback خودکار در صورت امتناع مدل
  - هر سرور سازگار با OpenAI، مثل **Ollama برای اجرای کاملاً محلی**
  - بدون هیچ مدلی، در حالت جست‌وجو
- **ربات تلگرام یا بله:** با webhook یا long polling. حالت polling آدرس عمومی و HTTPS لازم ندارد.
- **اتصال به n8n و CRM:** هم ورودی (API با کلید) و هم خروجی (webhook برای هر سؤالِ پاسخ‌داده‌شده). یک [workflow آماده‌ی n8n](#نمونه‌ی-آماده-گزارش-هر-سؤال-در-تلگرام) هم هست که در CI داخل n8n اجرا و امتحان می‌شود.
- **آماده‌ی استقرار:** Docker و Docker Compose، اجرای بدون دسترسی root، healthcheck، و CI در GitHub Actions که تست‌ها را اجرا می‌کند و کانتینر را می‌سازد و امتحان می‌کند.

## معماری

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

1. **بارگذاری:** متن از فایل بیرون کشیده و تمیز می‌شود، روی مرز جمله‌ها به بخش‌های همپوشان تقسیم می‌شود و در SQLite ایندکس می‌شود.
2. **جست‌وجو:** سؤال نرمال می‌شود و کلمه‌های پرتکرار (مثل «در»، «است») حذف می‌شوند. بعد BM25، و اگر فعال باشد جست‌وجوی برداری، مرتبط‌ترین بخش‌ها را پیدا می‌کنند.
3. **پاسخ:** بخش‌های شماره‌دار به مدل داده می‌شوند و جواب همراه با منابعش برمی‌گردد.

## راه‌اندازی سریع

### با ایمیج آماده

```bash
docker run -d -p 8000:8000 -v rag-data:/srv/data ghcr.io/m-sadeghsalami/persian-rag-assistant:1.0.0
```

ایمیج برای linux/amd64 و linux/arm64 ساخته شده است. برای تنظیم مدل زبانی، `--env-file .env` را هم اضافه کنید. هر نسخه با یک tag در GitHub منتشر می‌شود. ایمیج منتشرشده، پیش از ساختن release، با یک سند نمونه و یک سؤال امتحان می‌شود. فهرست تغییرات در [CHANGELOG.md](CHANGELOG.md) است.

### با Docker، از روی کد

```bash
cp .env.example .env        # کلید مدل یا آدرس Ollama را در .env بنویسید (اختیاری)
docker compose up -d --build
```

صفحه‌ی وب روی `http://localhost:8000` و مستندات API روی `http://localhost:8000/docs` باز می‌شود. دو سند نمونه در پوشه‌ی `samples/` هست که می‌توانید برای امتحان بارگذاری کنید.

### بدون Docker

```bash
python -m venv .venv
source .venv/bin/activate          # در ویندوز: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:get_app --factory --reload
```

## انتخاب مدل زبانی

| حالت | تنظیم در `.env` |
|---|---|
| Claude | `ANTHROPIC_API_KEY=...` (مدل پیش‌فرض: `claude-opus-5-5`) |
| Claude از طریق gateway | به‌علاوه‌ی `ANTHROPIC_BASE_URL=...`، و در صورت نیاز `ANTHROPIC_FALLBACKS=false` |
| Ollama، کاملاً محلی | `LLM_PROVIDER=openai`، `OPENAI_BASE_URL=http://host.docker.internal:11434/v1`، `OPENAI_API_KEY=ollama`، `LLM_MODEL=qwen2.5:7b` |
| هر سرور سازگار با OpenAI | `LLM_PROVIDER=openai`، `OPENAI_BASE_URL`، `OPENAI_API_KEY`، `LLM_MODEL` |
| بدون مدل | هیچ‌کدام. جواب‌ها در حالت جست‌وجو برمی‌گردند |

برای جست‌وجوی ترکیبی، یک مدل embedding سازگار با OpenAI تنظیم کنید. مثلاً مدل چندزبانه‌ی `bge-m3` روی Ollama که فارسی را هم پوشش می‌دهد:

```env
EMBEDDING_MODEL=bge-m3
EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1
EMBEDDING_API_KEY=ollama
```

همه‌ی تنظیم‌ها با توضیح در [`.env.example`](.env.example) آمده‌اند.

## API

```bash
# بارگذاری سند
curl -F "file=@samples/customer-support-faq.md" http://localhost:8000/api/documents

# پرسیدن سؤال
curl -X POST http://localhost:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "تا چند روز می‌توانم کالا را مرجوع کنم؟"}'
```

ساختار جواب (متن جواب در این نمونه برای توضیح نوشته شده است):

```json
{
  "answer": "تا ۷ روز پس از دریافت کالا، به شرط استفاده‌نشدن و سالم بودن بسته‌بندی [1].",
  "sources": [{"index": 1, "doc_id": 1, "title": "راهنمای پشتیبانی مشتریان: پرسش‌های پرتکرار", "text": "...", "score": 1.15}],
  "mode": "llm",
  "model": "claude-opus-5-5"
}
```

| مسیر | کار |
|---|---|
| `GET /api/health` | وضعیت سرور و مدل |
| `GET /api/documents` | فهرست اسناد |
| `POST /api/documents` | بارگذاری سند (`file` و `title` اختیاری) |
| `DELETE /api/documents/{id}` | حذف سند |
| `POST /api/ask` | پرسش: `{"question": "..."}` |
| `POST /telegram/webhook/{secret}` | دریافت پیام‌های ربات |

اگر `API_KEY` تنظیم شود، همه‌ی مسیرهای `/api` به‌جز `health` هدر `X-API-Key` لازم دارند.

## ربات تلگرام یا بله

ساده‌ترین راه long polling است که آدرس عمومی لازم ندارد:

```bash
# در .env:  TELEGRAM_BOT_TOKEN=...   (برای بله: TELEGRAM_API_BASE=https://tapi.bale.ai)
python -m app.telegram_polling
# یا با Docker:
docker compose --profile bot up -d
```

برای webhook، مقدار `TELEGRAM_WEBHOOK_SECRET` را تنظیم کنید و آدرس `https://your-domain/telegram/webhook/<SECRET>` را با متد `setWebhook` به Bot API بدهید.

## اتصال به n8n و CRM

**ورودی:** در n8n یک نود HTTP Request با متد `POST` به آدرس `/api/ask` بسازید. هدر `X-API-Key` را بگذارید و بدنه را `{"question": "{{ $json.message }}"}` قرار دهید. فیلدهای `answer` و `sources` جواب را می‌شود به هر نود بعدی داد، مثلاً پیام واتساپ یا ثبت در CRM.

**خروجی:** اگر `OUTBOUND_WEBHOOK_URL` تنظیم شود، بعد از هر جواب چنین رویدادی به آن آدرس فرستاده می‌شود. اگر `OUTBOUND_WEBHOOK_SECRET` هم تنظیم شده باشد، در هدر `X-Webhook-Secret` می‌آید.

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

خرابی این webhook هیچ‌وقت جواب کاربر را خراب نمی‌کند و فقط در لاگ ثبت می‌شود.

### نمونه‌ی آماده: گزارش هر سؤال در تلگرام

فایل [`n8n/question-answered-to-telegram.json`](n8n/question-answered-to-telegram.json) یک workflow آماده‌ی n8n است. رویداد `question.answered` را می‌گیرد، هدر `X-Webhook-Secret` را بررسی می‌کند و سؤال، جواب و منابع را در یک چت تلگرام گزارش می‌دهد. اگر جواب سؤالی در اسناد نباشد، پیام با هشدار مشخص می‌شود.

1. فایل را در n8n وارد کنید (Import from File).
2. برای نود **Question answered** یک credential از نوع **Header Auth** بسازید:
   - Name: `X-Webhook-Secret`
   - Value: همان `OUTBOUND_WEBHOOK_SECRET` برنامه

   درخواستی که این هدر را نداشته باشد یا مقدارش اشتباه باشد، جواب 403 می‌گیرد.
3. برای نود **Send to Telegram** یک credential از نوع **Telegram API** بسازید و **Chat ID** را وارد کنید. این credential فیلد Base URL هم دارد و برای بله می‌شود آن را `https://tapi.bale.ai` گذاشت، ولی این حالت امتحان نشده است.
4. workflow را منتشر (Publish) کنید. مقدار `OUTBOUND_WEBHOOK_URL` را آدرس production همین webhook بگذارید که به `/webhook/question-answered` ختم می‌شود.

**آزمون در CI:**

1. این فایل در n8n نسخه‌ی 3.6.6 (ایمیج رسمی Docker) وارد و با credentialهای آزمایشی منتشر می‌شود.
2. رویداد نمونه‌ی [`n8n/sample-event.json`](n8n/sample-event.json) سه بار به آن فرستاده می‌شود: بدون هدر، با مقدار اشتباه و با مقدار درست.
3. دو درخواست اول 403 می‌گیرند. فقط سومی به یک API جعلی تلگرام می‌رسد و متن پیامش بررسی می‌شود.

یک تست هم بررسی می‌کند که رویداد نمونه همان ساختاری را دارد که برنامه می‌فرستد.

## ارزیابی کیفیت جست‌وجو

پوشه‌ی [`eval/`](eval/) مجموعه‌ای از ۲۷ سؤال دست‌نویس روی دو سند نمونه دارد:

- ۲۲ سؤال که جوابشان در اسناد هست:
  - ۷ سؤال با همان کلمه‌های سند
  - ۷ سؤال با کلمه‌های دیگر
  - ۴ سؤال تایپ‌شده با کیبورد عربی
  - ۴ سؤال با ارقام لاتین یا عربی
- ۵ سؤال بی‌ربط که نباید نتیجه‌ای بدهند.

برای هر سؤال، سند درست و عبارتی که باید در بخش پیداشده باشد مشخص شده است.

```bash
python -m eval.run
```

نتیجه‌ی جست‌وجوی کلیدواژه‌ای (BM25) با تنظیم پیش‌فرض: اندازه‌ی بخش ۹۰۰ نویسه و همپوشانی ۱۵۰ نویسه، که دو سند را به ۵ بخش تقسیم می‌کند، و ۵ نتیجه برای هر سؤال.

| معیار | مقدار |
|---|---|
| hit@1 (بخش درست، اولین نتیجه است) | 0.82 |
| hit@3 | 0.91 |
| MRR | 0.86 |
| سؤال بی‌ربطی که نتیجه‌ای نداد | ۳ از ۵ |

- همه‌ی سؤال‌های کیبورد عربی و ارقام لاتین یا عربی در رتبه‌ی اول پیدا می‌شوند. این کار نرمال‌سازی متن است.
- دو سؤالی که با کلمه‌های کاملاً متفاوت پرسیده شده‌اند، مثل «ضمانت گوشی» به‌جای «گارانتی»، پیدا نمی‌شوند، چون جست‌وجوی کلیدواژه‌ای به کلمه‌ی مشترک نیاز دارد. جست‌وجوی ترکیبی با embedding برای همین حالت ساخته شده، ولی هنوز با یک مدل embedding واقعی سنجیده نشده است.
- دو سؤال بی‌ربط با اسناد کلمه‌ی مشترک دارند و نتیجه برمی‌گردانند، مثل «ساعت کاری بانک ملی». در این حالت، تشخیص اینکه جواب در اسناد نیست با مدل زبانی است.

این ارزیابی جزو تست‌ها هم اجرا می‌شود. اگر کیفیت جست‌وجو کمی پایین‌تر از همین اعداد بیاید، تست شکست می‌خورد. گزارش کامل هر اجرا هم در خلاصه‌ی CI نوشته می‌شود.

## نسخه‌ی نمایشی در مرورگر

[نسخه‌ی نمایشی](https://m-sadeghsalami.github.io/persian-rag-assistant/) همان صفحه‌ی وب برنامه است که بدون سرور روی GitHub Pages اجرا می‌شود:

- دو سند نمونه با همان کد سرور بخش‌بندی و ایندکس می‌شوند. بخش‌ها و توکن‌هایی که SQLite FTS5 برایشان ذخیره کرده، در یک فایل JSON کنار صفحه قرار می‌گیرند.
- جست‌وجو در خود مرورگر انجام می‌شود. [`demo/search.js`](demo/search.js) نرمال‌سازی سؤال و رتبه‌بندی `bm25()` در FTS5 را به JavaScript برگردانده است.
- یک تست این کد را با Node روی همه‌ی سؤال‌های ارزیابی و چند حالت خاص اجرا می‌کند. رتبه‌بندی و امتیازها باید با خود SQLite یکی باشند.
- این نسخه مدل زبانی ندارد و بارگذاری و حذف سند در آن غیرفعال است.

## تست

```bash
pytest
ruff check .
```

تست‌ها به هیچ کلید یا سرویس بیرونی نیاز ندارند. مدل، embedding و API تلگرام با نسخه‌های جعلی جایگزین می‌شوند. کد اتصال به Claude و سرورهای سازگار با OpenAI هم با سرور HTTP شبیه‌سازی‌شده تست می‌شود، از ساختن درخواست تا خواندن جواب و مدیریت خطا. در CI این کارها هم انجام می‌شود:

- کانتینر Docker ساخته و با یک سؤال واقعی امتحان می‌شود.
- workflow نمونه داخل n8n اجرا می‌شود.
- CodeQL کد Python و JavaScript را بررسی می‌کند.

## ساختار پروژه

```text
app/
  main.py              FastAPI: API، صفحه‌ی وب، webhook ربات
  rag.py               بارگذاری، جست‌وجو، ساخت پرامپت و پاسخ
  store.py             SQLite + FTS5 و بردارها
  text.py              نرمال‌سازی فارسی، توکن‌سازی، بخش‌بندی متن
  extract.py           استخراج متن از PDF، DOCX، TXT و MD
  llm.py               Claude و مدل‌های سازگار با OpenAI، embedding
  integrations.py      ربات تلگرام/بله و webhook خروجی
  telegram_polling.py  اجرای ربات با long polling
  static/              صفحه‌ی وب (HTML، CSS و JavaScript بدون فریم‌ورک)
samples/               دو سند نمونه‌ی ساختگی
eval/                  ارزیابی کیفیت جست‌وجو: سؤال‌ها و اسکریپت
n8n/                   workflow نمونه‌ی n8n و رویداد نمونه
demo/                  نسخه‌ی نمایشی: جست‌وجو در JavaScript و ساخت صفحه
tests/                 تست‌ها
```

## محدودیت‌ها و قدم‌های بعدی

- PDFهای اسکن‌شده متن ندارند و OCR لازم دارند. بعضی PDFهای فارسی هم ترتیب حروف را هنگام استخراج به‌هم می‌ریزند.
- جست‌وجوی برداری brute-force است و برای چند هزار بخش کافی است. برای حجم بیشتر، pgvector یا Qdrant مناسب‌ترند.
- هر سؤال مستقل است و گفتگو حافظه ندارد.
- یک کلید API برای کل سرور است و جداسازی کاربران یا سازمان‌ها ندارد.

## درباره‌ی ساخت

این پروژه با کمک ابزارهای هوش مصنوعی (Claude Code) نوشته شده است. همه‌ی بخش‌ها با تست خودکار بررسی شده‌اند و جریان کامل برنامه، از بارگذاری تا جواب، روی سرور واقعی اجرا و امتحان شده است.

## مجوز

[MIT](LICENSE)
