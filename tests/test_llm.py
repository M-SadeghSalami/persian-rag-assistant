"""The provider wrappers against mock HTTP servers: request shape, response parsing, errors."""

import asyncio
import json

import anthropic
import httpx2
import openai
import pytest

from app.llm import AnthropicLLM, LLMError, OpenAICompatibleLLM


def anthropic_client(handler) -> anthropic.AsyncAnthropic:
    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
    return anthropic.AsyncAnthropic(api_key="test-key", http_client=http, max_retries=0)


def openai_client(handler) -> openai.AsyncOpenAI:
    http = openai.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
    return openai.AsyncOpenAI(api_key="test-key", base_url="http://llm.local/v1", http_client=http, max_retries=0)


def claude_message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [{"type": "thinking", "thinking": "", "signature": "sig"}, {"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


def test_anthropic_request_and_answer():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx2.Response(200, json=claude_message("The answer [1]"))

    llm = AnthropicLLM("claude-opus-5-5", "medium", 16000, fallbacks=True, client=anthropic_client(handler))
    completion = asyncio.run(llm.complete("system prompt", "question"))

    assert completion.text == "The answer [1]" and completion.model == "claude-opus-5-5"
    assert (completion.input_tokens, completion.output_tokens) == (10, 5)
    body = json.loads(seen[0].content)
    assert body["model"] == "claude-opus-5-5" and body["system"] == "system prompt"
    assert body["output_config"] == {"effort": "medium"} and body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in seen[0].headers["anthropic-beta"]


def test_anthropic_without_fallbacks_uses_the_plain_endpoint():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx2.Response(200, json=claude_message("ok"))

    llm = AnthropicLLM("claude-opus-5-5", "low", 16000, fallbacks=False, client=anthropic_client(handler))
    asyncio.run(llm.complete("s", "q"))
    assert "fallbacks" not in json.loads(seen[0].content)
    assert "anthropic-beta" not in seen[0].headers


def test_anthropic_refusal_and_errors_become_llm_errors():
    refusal = AnthropicLLM(
        "claude-opus-5-5",
        "medium",
        16000,
        fallbacks=True,
        client=anthropic_client(lambda r: httpx2.Response(200, json=claude_message("", "refusal"))),
    )
    with pytest.raises(LLMError, match="declined"):
        asyncio.run(refusal.complete("s", "q"))

    error = {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}
    unauthorized = AnthropicLLM(
        "claude-opus-5-5",
        "medium",
        16000,
        fallbacks=True,
        client=anthropic_client(lambda r: httpx2.Response(401, json=error)),
    )
    with pytest.raises(LLMError, match="API key"):
        asyncio.run(unauthorized.complete("s", "q"))


def test_openai_compatible_request_and_answer():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx2.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": "qwen2.5:7b",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": " The answer [2] "},
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 7, "total_tokens": 127},
            },
        )

    llm = OpenAICompatibleLLM("qwen2.5:7b", client=openai_client(handler))
    completion = asyncio.run(llm.complete("system prompt", "question"))

    assert completion.text == "The answer [2]" and completion.model == "qwen2.5:7b"
    assert (completion.input_tokens, completion.output_tokens) == (120, 7)
    assert str(seen[0].url) == "http://llm.local/v1/chat/completions"
    body = json.loads(seen[0].content)
    assert body["messages"] == [{"role": "system", "content": "system prompt"}, {"role": "user", "content": "question"}]


def test_openai_compatible_without_usage():
    def handler(request):
        message = {"role": "assistant", "content": "ok"}
        return httpx2.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": "qwen2.5:7b",
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
            },
        )

    completion = asyncio.run(OpenAICompatibleLLM("qwen2.5:7b", client=openai_client(handler)).complete("s", "q"))
    assert completion.text == "ok"
    assert completion.input_tokens is None and completion.output_tokens is None


def test_openai_compatible_server_down():
    def handler(request):
        raise httpx2.ConnectError("connection refused", request=request)

    llm = OpenAICompatibleLLM("qwen2.5:7b", client=openai_client(handler))
    with pytest.raises(LLMError, match="Could not connect"):
        asyncio.run(llm.complete("s", "q"))
