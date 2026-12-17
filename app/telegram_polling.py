"""Run the bot with long polling instead of a webhook: no public URL or HTTPS needed.

python -m app.telegram_polling
"""

from __future__ import annotations

import asyncio
import contextlib
import logging

import httpx

from .config import load_settings
from .integrations import TelegramBot, WebhookNotifier, handle_telegram_update
from .llm import build_embedder, build_llm
from .rag import RAGService
from .store import Store

log = logging.getLogger("telegram_polling")


async def run() -> None:
    settings = load_settings()
    if not settings.telegram_bot_token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN first.")
    rag = RAGService(
        Store(settings.db_path),
        build_llm(settings),
        build_embedder(settings),
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        top_k=settings.top_k,
    )
    async with httpx.AsyncClient() as http:
        bot = TelegramBot(settings.telegram_bot_token, http, settings.telegram_api_base)
        notifier = WebhookNotifier(settings.outbound_webhook_url, settings.outbound_webhook_secret, http)
        await bot.call("deleteWebhook")  # getUpdates does not work while a webhook is set
        log.info("polling for messages; press Ctrl+C to stop")
        offset = 0
        while True:
            try:
                updates = await bot.call("getUpdates", http_timeout=50, timeout=40, offset=offset)
            except (httpx.HTTPError, RuntimeError) as e:
                log.warning("getUpdates failed: %s; retrying in 5 s", e)
                await asyncio.sleep(5)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                try:
                    await handle_telegram_update(update, rag, bot, notifier)
                except Exception:
                    log.exception("could not handle update %s", update.get("update_id"))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run())


if __name__ == "__main__":
    main()
