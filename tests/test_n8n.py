"""The n8n example must match what the app sends. CI also imports it into n8n and runs it."""

import asyncio
import json
import re
from pathlib import Path

import httpx

from app.integrations import WebhookNotifier
from app.rag import Answer, Source

N8N = Path(__file__).resolve().parent.parent / "n8n"
WORKFLOW = json.loads((N8N / "question-answered-to-telegram.json").read_text(encoding="utf-8"))
SAMPLE_EVENT = json.loads((N8N / "sample-event.json").read_text(encoding="utf-8"))


def sent_payload() -> dict:
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200)

    async def send():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            answer = Answer("The answer [1]", [Source(1, 3, "A document", "Some text", 1.0)], mode="llm", model="m")
            await WebhookNotifier("https://n8n.example/webhook/x", "secret", http).question_answered(
                "A question", answer, channel="api", user=None
            )

    asyncio.run(send())
    return sent[0]


def node(node_type: str) -> dict:
    [found] = [n for n in WORKFLOW["nodes"] if n["type"] == node_type]
    return found


def test_sample_event_has_the_shape_the_app_sends():
    payload = sent_payload()
    assert SAMPLE_EVENT.keys() == payload.keys()
    assert SAMPLE_EVENT["event"] == "question.answered"
    assert all(source.keys() == payload["sources"][0].keys() for source in SAMPLE_EVENT["sources"])


def test_webhook_checks_the_secret_header_and_feeds_telegram():
    webhook = node("n8n-nodes-base.webhook")["parameters"]
    assert webhook["httpMethod"] == "POST"
    assert webhook["path"] == "question-answered"
    assert webhook["authentication"] == "headerAuth"

    telegram = node("n8n-nodes-base.telegram")
    [[link]] = WORKFLOW["connections"][node("n8n-nodes-base.webhook")["name"]]["main"]
    assert link["node"] == telegram["name"]
    assert telegram["parameters"]["additionalFields"]["appendAttribution"] is False


def test_workflow_ships_without_credentials_and_reads_only_sent_fields():
    assert all("credentials" not in n for n in WORKFLOW["nodes"])
    text = node("n8n-nodes-base.telegram")["parameters"]["text"]
    used = set(re.findall(r"\$json\.body\.(\w+)", text))
    assert used and used <= sent_payload().keys()
