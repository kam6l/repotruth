from __future__ import annotations

from typing import Any, ClassVar, cast
from uuid import UUID

from arq.connections import RedisSettings
from arq.typing import WorkerSettingsType

from prooflayer.config import get_settings
from prooflayer.infrastructure.database import Database
from prooflayer.infrastructure.files import RepositoryScanner
from prooflayer.infrastructure.git import GitService
from prooflayer.infrastructure.store import PostgresStore
from prooflayer.logging import configure_logging
from prooflayer.parsing import ParserRegistry, SymbolAwareChunker
from prooflayer.services.embedding import LocalHashEmbeddingProvider
from prooflayer.services.indexing import IndexingService


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    database = Database(settings)
    store = PostgresStore(database)
    ctx["database"] = database
    ctx["store"] = store
    ctx["indexing"] = IndexingService(
        store=store,
        git=GitService(),
        scanner=RepositoryScanner(ParserRegistry(), settings.max_file_bytes),
        chunker=SymbolAwareChunker(),
        embedding_provider=LocalHashEmbeddingProvider(settings.embedding_dimensions),
    )


async def shutdown(ctx: dict[str, Any]) -> None:
    await ctx["database"].close()


async def index_repository(
    ctx: dict[str, Any],
    organization_id: str,
    repository_id: str,
    job_id: str,
) -> dict[str, object]:
    org_uuid, repository_uuid, job_uuid = (
        UUID(organization_id),
        UUID(repository_id),
        UUID(job_id),
    )
    service: IndexingService = ctx["indexing"]
    store: PostgresStore = ctx["store"]
    try:
        result = await service.index(org_uuid, repository_uuid, job_uuid)
    except Exception as error:
        await store.update_job(
            org_uuid,
            job_uuid,
            status="failed",
            progress=0.0,
            error_code=type(error).__name__,
            error_message=str(error)[:2000],
        )
        raise
    return {
        "repository_version_id": str(result.repository_version_id),
        "commit_sha": result.commit_sha,
    }


class WorkerSettings:
    functions: ClassVar[list[object]] = [index_repository]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 4
    job_timeout = 900
    max_tries = 3
    health_check_interval = 30


def run() -> None:
    from arq import run_worker

    run_worker(cast(WorkerSettingsType, WorkerSettings))
