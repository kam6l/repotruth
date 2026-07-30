from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from arq.connections import RedisSettings, create_pool
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_client import make_asgi_app
from sqlalchemy import text

from prooflayer.api.routes.query import router as query_router
from prooflayer.api.routes.repositories import router as repositories_router
from prooflayer.config import get_settings
from prooflayer.infrastructure.database import Database
from prooflayer.infrastructure.store import PostgresStore
from prooflayer.logging import configure_logging
from prooflayer.services.answers import AnswerService
from prooflayer.services.citations import CitationService
from prooflayer.services.context_packs import ContextPackService
from prooflayer.services.embedding import LocalHashEmbeddingProvider
from prooflayer.services.retrieval import RetrievalService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    if not settings.local_only:
        raise RuntimeError(
            "multi-user authentication is not implemented in this milestone; "
            "PROOFLAYER_LOCAL_ONLY must remain true"
        )
    database = Database(settings)
    store = PostgresStore(database)
    embedding = LocalHashEmbeddingProvider(settings.embedding_dimensions)
    retrieval = RetrievalService(store, embedding)
    citations = CitationService(store)
    app.state.settings = settings
    app.state.database = database
    app.state.store = store
    app.state.retrieval = retrieval
    app.state.answers = AnswerService(retrieval, citations, store)
    app.state.context_packs = ContextPackService(retrieval, citations)
    app.state.redis = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    yield
    await app.state.redis.aclose()
    await database.close()


app = FastAPI(
    title="ProofLayer API",
    version="0.1.0-dev",
    description="Provenance-first repository knowledge infrastructure.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Organization-ID"],
)
app.include_router(repositories_router, prefix="/api/v1")
app.include_router(query_router, prefix="/api/v1")
app.mount("/metrics", make_asgi_app())
FastAPIInstrumentor.instrument_app(app)


@app.get("/health/live", tags=["health"])
async def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def ready() -> dict[str, str]:
    async with app.state.database.engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
    await app.state.redis.ping()
    return {"status": "ready"}


def run() -> None:
    uvicorn.run("prooflayer.api.main:app", host="127.0.0.1", port=8000)
