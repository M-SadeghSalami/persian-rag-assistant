# Security policy

## Reporting a vulnerability

If you find a security problem, report it privately with **Report a vulnerability** on this repository's **Security** tab. Please do not open a public issue for a security problem. Fixes are made on the latest version of the `main` branch.

## What the API key protects

If `API_KEY` is set, these routes require the `X-API-Key` header with the same value. The key is compared in constant time.

- `GET /api/documents`: list documents
- `POST /api/documents`: upload a document
- `DELETE /api/documents/{id}`: delete a document
- `POST /api/ask`: ask a question; the response contains text from parts of the documents

These are available without a key:

- **`GET /api/health`:** the language model provider, the model name, whether hybrid search is on, and whether a key is required.
- **The web page and `/docs`:** only static files and the API documentation. They show no data, because the page's own requests also need the key.
- **`POST /telegram/webhook/{secret}`:** protected by `TELEGRAM_WEBHOOK_SECRET` in the URL; a wrong value returns 404.

Without `API_KEY`, anyone with network access to the server can read, add or delete documents. Do not put the server on the internet without a key.

## Deployment notes

- Run the server behind HTTPS (for example, behind a reverse proxy), because the key is sent in a header with every request.
- One key covers the whole server; users and organizations are not separated. The web page keeps the key in the browser's `localStorage`.
- `OUTBOUND_WEBHOOK_SECRET` is sent to the webhook receiver in the `X-Webhook-Secret` header. The receiver must check it. The example n8n workflow does this with Header Auth.
- Document text goes to the model as data, not as instructions. This lowers the risk of prompt injection but does not remove it. Only upload documents from sources you know.
