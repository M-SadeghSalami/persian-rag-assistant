"""Messaging and webhook integrations: a Telegram-style bot and outbound webhooks for n8n or a CRM."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from .llm import LLMError
from .rag import Answer, RAGService

log = logging.getLogger(__name__)

TELEGRAM_LIMIT = 4096
WELCOME = (
    "Hi! I'm a document assistant.\n"
    "Send me a question and I'll answer it from the uploaded documents, with the source of each answer. "
    "You can ask in English or in Persian."
)
TEXT_ONLY = "For now, I can only answer text messages."


class TelegramBot:
    """Minimal Bot API client. Works with Telegram and with servers that copy its API, such as Bale."""

    def __init__(self, token: str, http: httpx.AsyncClient, api_base: str = "https://api.telegram.org"):
        self._url = f"{api_base.rstrip('/')}/bot{token}"
        self._http = http

    async def call(self, method: str, *, http_timeout: float = 30, **params: Any) -> Any:
        response = await self._http.post(f"{self._url}/{method}", json=params, timeout=http_timeout)
        body = response.json()
        if not body.get("ok"):
            raise RuntimeError(f"{method} failed: {body.get('description', response.status_code)}")
        return body.get("result")

    async def send_message(self, chat_id: int, text: str, reply_to: int | None = None) -> None:
        for start in range(0, len(text), TELEGRAM_LIMIT):
            params: dict[str, Any] = {"chat_id": chat_id, "text": text[start : start + TELEGRAM_LIMIT]}
            if reply_to and start == 0:
                params["reply_to_message_id"] = reply_to
            await self.call("sendMessage", **params)


def format_for_chat(answer: Answer) -> str:
    lines = [answer.answer]
    if answer.mode == "search":
        for source in answer.sources[:3]:
            lines.append(f"\n[{source.index}] {source.title}:\n{source.text[:600]}")
    elif answer.sources:
        lines.append("\nSources:")
        lines.extend(f"[{s.index}] {s.title}" for s in answer.sources)
    return "\n".join(lines)


class WebhookNotifier:
    """Posts each answered question to a URL, e.g. an n8n Webhook node that logs it to a CRM."""

    def __init__(self, url: str | None, secret: str | None, http: httpx.AsyncClient):
        self.url = url
        self._secret = secret
        self._http = http

    async def question_answered(self, question: str, answer: Answer, channel: str, user: str | None = None) -> None:
        if not self.url:
            return
        payload = {
            "event": "question.answered",
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "channel": channel,
            "user": user,
            "question": question,
            "answer": answer.answer,
            "mode": answer.mode,
            "model": answer.model,
            "sources": [{"index": s.index, "doc_id": s.doc_id, "title": s.title} for s in answer.sources],
        }
        headers = {"X-Webhook-Secret": self._secret} if self._secret else {}
        try:
            response = await self._http.post(self.url, json=payload, headers=headers, timeout=10)
            response.raise_for_status()
        except httpx.HTTPError as e:
            # A logging hook must never break the answer the user is waiting for.
            log.warning("outbound webhook failed: %s", e)


async def handle_telegram_update(
    update: dict[str, Any], rag: RAGService, bot: TelegramBot, notifier: WebhookNotifier
) -> None:
    message = update.get("message")
    if not message or "chat" not in message:
        return
    chat_id = message["chat"]["id"]
    message_id = message.get("message_id")
    text = (message.get("text") or "").strip()

    if not text:
        await bot.send_message(chat_id, TEXT_ONLY, reply_to=message_id)
        return
    if text.startswith(("/start", "/help")):
        await bot.send_message(chat_id, WELCOME)
        return

    try:
        answer = await rag.ask(text)
    except LLMError as e:
        await bot.send_message(chat_id, str(e), reply_to=message_id)
        return
    await bot.send_message(chat_id, format_for_chat(answer), reply_to=message_id)
    sender = message.get("from") or {}
    await notifier.question_answered(text, answer, channel="telegram", user=sender.get("username"))
