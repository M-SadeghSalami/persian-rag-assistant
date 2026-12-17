"""Settings, read from environment variables or a .env file."""

from __future__ import annotations

import os
from typing import Literal

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    db_path: str = "data/rag.db"
    # When set, every /api route except /api/health needs the header X-API-Key.
    api_key: str | None = None

    # auto: Claude when ANTHROPIC_API_KEY is set, else an OpenAI-compatible server
    # when OPENAI_BASE_URL or OPENAI_API_KEY is set, else no model (search-only answers).
    llm_provider: Literal["auto", "anthropic", "openai", "none"] = "auto"
    llm_model: str | None = None
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    # Server-side refusal fallbacks for Claude; turn off for gateways that reject beta parameters.
    anthropic_fallbacks: bool = True
    llm_max_tokens: int = 16000

    # Optional embeddings from an OpenAI-compatible endpoint (OpenAI, Ollama, a gateway, ...).
    # When set, search is hybrid: BM25 and vectors fused with reciprocal rank fusion.
    embedding_model: str | None = None
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None

    chunk_size: int = 900
    chunk_overlap: int = 150
    top_k: int = 5
    max_upload_mb: int = 10

    # Telegram, or any server with the same Bot API (e.g. Bale: https://tapi.bale.ai).
    telegram_bot_token: str | None = None
    telegram_api_base: str = "https://api.telegram.org"
    telegram_webhook_secret: str | None = None

    # Optional: POST every answered question to this URL (an n8n webhook, a CRM, ...).
    outbound_webhook_url: str | None = None
    outbound_webhook_secret: str | None = None

    def resolved_provider(self) -> str:
        if self.llm_provider != "auto":
            return self.llm_provider
        if os.environ.get("ANTHROPIC_API_KEY"):
            return "anthropic"
        if os.environ.get("OPENAI_BASE_URL") or os.environ.get("OPENAI_API_KEY"):
            return "openai"
        return "none"


def load_settings() -> Settings:
    # Export .env to the process environment too: the Anthropic and OpenAI SDKs
    # read their keys (ANTHROPIC_API_KEY, OPENAI_API_KEY, ...) from there.
    load_dotenv(".env", override=False)  # the same file, relative to the working directory
    return Settings()
