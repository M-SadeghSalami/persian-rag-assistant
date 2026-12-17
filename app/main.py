"""HTTP API, web UI and bot webhook."""

from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings, load_settings
from .extract import UnreadableFileError, UnsupportedFileError
from .integrations import TelegramBot, WebhookNotifier, handle_telegram_update
from .llm import LLM, Embedder, LLMError, build_embedder, build_llm
from .rag import EmptyDocumentError, RAGService
from .store import Store

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def create_app(
    settings: Settings | None = None,
    *,
    llm: LLM | None = None,
    embedder: Embedder | None = None,
    http: httpx.AsyncClient | None = None,
) -> FastAPI:
    """Build the app. Tests pass fakes for the model, the embedder and the HTTP client."""
    settings = settings or load_settings()
    llm = llm if llm is not None else build_llm(settings)
    embedder = embedder if embedder is not None else build_embedder(settings)
    http = http or httpx.AsyncClient()

    rag = RAGService(
        Store(settings.db_path),
        llm,
        embedder,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        top_k=settings.top_k,
    )
    notifier = WebhookNotifier(settings.outbound_webhook_url, settings.outbound_webhook_secret, http)
    bot = (
        TelegramBot(settings.telegram_bot_token, http, settings.telegram_api_base)
        if settings.telegram_bot_token
        else None
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await http.aclose()

    app = FastAPI(title="Document Q&A Assistant", version="1.1.0", lifespan=lifespan)
    app.state.rag = rag

    def require_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
        if settings.api_key and not secrets.compare_digest(x_api_key or "", settings.api_key):
            raise HTTPException(401, "Missing or invalid X-API-Key header")

    protected = [Depends(require_key)]

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "llm": settings.resolved_provider(),
            "model": llm.model if llm else None,
            "hybrid_search": embedder is not None,
            "auth_required": bool(settings.api_key),
        }

    @app.get("/api/documents", dependencies=protected)
    def list_documents() -> list[dict[str, Any]]:
        return [asdict(d) for d in rag.store.list_documents()]

    @app.post("/api/documents", status_code=201, dependencies=protected)
    async def upload_document(
        file: Annotated[UploadFile, File()],
        title: Annotated[str | None, Form()] = None,
    ) -> dict[str, Any]:
        limit = settings.max_upload_mb * 1024 * 1024
        data = await file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
        try:
            document = await rag.add_document(file.filename or "document.txt", data, title)
        except UnsupportedFileError as e:
            raise HTTPException(415, str(e)) from e
        except (EmptyDocumentError, UnreadableFileError) as e:
            raise HTTPException(422, str(e)) from e
        except LLMError as e:  # the embedding service failed
            raise HTTPException(502, str(e)) from e
        return asdict(document)

    @app.delete("/api/documents/{doc_id}", status_code=204, dependencies=protected)
    def delete_document(doc_id: int) -> Response:
        if not rag.store.delete_document(doc_id):
            raise HTTPException(404, "Document not found")
        return Response(status_code=204)

    @app.post("/api/ask", dependencies=protected)
    async def ask(body: AskRequest, background: BackgroundTasks) -> dict[str, Any]:
        try:
            answer = await rag.ask(body.question)
        except LLMError as e:
            raise HTTPException(502, str(e)) from e
        background.add_task(notifier.question_answered, body.question, answer, "api")
        return asdict(answer)

    @app.post("/telegram/webhook/{secret}", include_in_schema=False)
    async def telegram_webhook(secret: str, request: Request, background: BackgroundTasks) -> dict[str, bool]:
        expected = settings.telegram_webhook_secret
        if bot is None or not expected or not secrets.compare_digest(secret, expected):
            raise HTTPException(404)
        update = await request.json()
        # Answer Telegram at once; the reply is sent when the model is done.
        background.add_task(handle_telegram_update, update, rag, bot, notifier)
        return {"ok": True}

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="ui")
    return app


def get_app() -> FastAPI:
    """Entry point for uvicorn: `uvicorn app.main:get_app --factory`."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return create_app()
