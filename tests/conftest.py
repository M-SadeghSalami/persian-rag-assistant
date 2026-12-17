import json
import zlib
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.llm import Completion
from app.main import create_app
from app.text import tokenize

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


class FakeLLM:
    model = "fake-model"

    def __init__(self, reply: str = "Full-time employees get 26 days of paid annual leave a year [1]."):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    async def complete(self, system: str, user: str) -> Completion:
        self.calls.append((system, user))
        return Completion(self.reply, self.model)


class FakeEmbedder:
    """Bag-of-words vectors: texts that share words get similar vectors."""

    dims = 256

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * self.dims
            for token in tokenize(text):
                vector[zlib.crc32(token.encode()) % self.dims] += 1.0
            vectors.append(vector)
        return vectors


class HttpRecorder:
    """An httpx transport that answers like the Telegram Bot API and records every request."""

    def __init__(self):
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"ok": True, "result": {}})

    def bodies(self, url_part: str) -> list[dict]:
        return [json.loads(r.content) for r in self.requests if url_part in str(r.url)]


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(_env_file=None, db_path=str(tmp_path / "test.db"), llm_provider="none")


@pytest.fixture
def recorder() -> HttpRecorder:
    return HttpRecorder()


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def make_client(settings, recorder):
    def make(llm=None, embedder=None, **overrides) -> TestClient:
        app_settings = settings.model_copy(update=overrides)
        http = httpx.AsyncClient(transport=httpx.MockTransport(recorder))
        return TestClient(create_app(app_settings, llm=llm, embedder=embedder, http=http))

    return make


def sample_bytes(name: str) -> bytes:
    """A sample document: English by default, the Persian version with a "fa/" prefix."""
    return (SAMPLES / name).read_bytes()
