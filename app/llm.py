"""Language-model and embedding clients behind small interfaces.

Two providers: Claude through the official Anthropic SDK, and any server with an
OpenAI-compatible API (OpenAI, Ollama, vLLM, LM Studio, or a gateway) through the
OpenAI SDK. Tests swap these for fakes.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from .config import Settings

log = logging.getLogger(__name__)

DEFAULT_ANTHROPIC_MODEL = "claude-opus-5-5"


class LLMError(RuntimeError):
    """The model could not produce an answer; the message is safe to show to users."""


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    # Token counts, when the provider reports them.
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLM(Protocol):
    model: str

    async def complete(self, system: str, user: str) -> Completion: ...


class Embedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class AnthropicLLM:
    def __init__(self, model: str, effort: str, max_tokens: int, fallbacks: bool, client: Any = None):
        import anthropic

        self._anthropic = anthropic
        # Credentials come from the environment: ANTHROPIC_API_KEY (or ANTHROPIC_BASE_URL for a gateway).
        self._client = client or anthropic.AsyncAnthropic()
        self.model = model
        self._effort = effort
        self._max_tokens = max_tokens
        self._fallbacks = fallbacks

    async def complete(self, system: str, user: str) -> Completion:
        anthropic = self._anthropic
        request = dict(
            model=self.model,
            max_tokens=self._max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": self._effort},
        )
        try:
            if self._fallbacks:
                # If the model declines, the API reruns the request on a fallback model in the same call.
                response = await self._client.beta.messages.create(
                    **request, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
                )
            else:
                response = await self._client.messages.create(**request)
        except anthropic.AuthenticationError as e:
            raise LLMError("The language model's API key is not valid.") from e
        except anthropic.RateLimitError as e:
            raise LLMError("The language model's rate limit was reached. Try again in a moment.") from e
        except anthropic.APIStatusError as e:
            log.error("Anthropic API error %s (request %s): %s", e.status_code, e.request_id, e.message)
            raise LLMError("The language model service returned an error. Try again.") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Could not connect to the language model service.") from e

        if response.stop_reason == "refusal":
            raise LLMError("The language model declined to answer this question.")
        text = "".join(block.text for block in response.content if block.type == "text").strip()
        if response.stop_reason == "max_tokens":
            log.warning("answer hit max_tokens (%s) and was cut off", self._max_tokens)
        usage = response.usage
        return Completion(
            text=text, model=response.model, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens
        )


class OpenAICompatibleLLM:
    def __init__(self, model: str, client: Any = None):
        import openai

        self._openai = openai
        # Reads OPENAI_API_KEY and OPENAI_BASE_URL (e.g. http://localhost:11434/v1 for Ollama).
        self._client = client or openai.AsyncOpenAI()
        self.model = model

    async def complete(self, system: str, user: str) -> Completion:
        openai = self._openai
        try:
            response = await self._client.chat.completions.create(
                # No max_tokens: servers disagree on its name and limits; their defaults suit short answers.
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            )
        except openai.APIStatusError as e:
            log.error("OpenAI-compatible API error %s: %s", e.status_code, e.message)
            raise LLMError("The language model service returned an error. Try again.") from e
        except openai.APIConnectionError as e:
            raise LLMError("Could not connect to the language model service.") from e
        text = (response.choices[0].message.content or "").strip() if response.choices else ""
        usage = response.usage
        return Completion(
            text=text,
            model=response.model or self.model,
            input_tokens=usage.prompt_tokens if usage else None,
            output_tokens=usage.completion_tokens if usage else None,
        )


class OpenAICompatibleEmbedder:
    def __init__(self, model: str, base_url: str | None, api_key: str | None, batch_size: int = 64):
        import openai

        self._openai = openai
        options = {"base_url": base_url, "api_key": api_key}
        # Unset options fall back to OPENAI_BASE_URL and OPENAI_API_KEY.
        self._client = openai.AsyncOpenAI(**{k: v for k, v in options.items() if v})
        self.model = model
        self._batch_size = batch_size

    async def embed(self, texts: list[str]) -> list[list[float]]:
        openai = self._openai
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            try:
                response = await self._client.embeddings.create(model=self.model, input=batch)
            except openai.APIStatusError as e:
                log.error("embedding API error %s: %s", e.status_code, e.message)
                raise LLMError("The embedding service returned an error. Try again.") from e
            except openai.APIConnectionError as e:
                raise LLMError("Could not connect to the embedding service.") from e
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda d: d.index))
        return vectors


def build_llm(settings: Settings) -> LLM | None:
    provider = settings.resolved_provider()
    if provider == "anthropic":
        return AnthropicLLM(
            model=settings.llm_model or DEFAULT_ANTHROPIC_MODEL,
            effort=settings.llm_effort,
            max_tokens=settings.llm_max_tokens,
            fallbacks=settings.anthropic_fallbacks,
        )
    if provider == "openai":
        if not settings.llm_model:
            raise ValueError("LLM_MODEL is required with an OpenAI-compatible provider (e.g. qwen2.5:7b on Ollama)")
        return OpenAICompatibleLLM(model=settings.llm_model)
    return None


def build_embedder(settings: Settings) -> Embedder | None:
    if not settings.embedding_model:
        return None
    return OpenAICompatibleEmbedder(
        model=settings.embedding_model,
        base_url=settings.embedding_base_url,
        api_key=settings.embedding_api_key,
    )
