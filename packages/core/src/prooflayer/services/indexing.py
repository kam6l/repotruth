from __future__ import annotations

from pathlib import Path
from uuid import UUID

import structlog

from prooflayer.domain.models import IndexResult
from prooflayer.infrastructure.files import RepositoryScanner
from prooflayer.infrastructure.git import GitService
from prooflayer.infrastructure.store import PostgresStore
from prooflayer.parsing.chunker import SymbolAwareChunker
from prooflayer.services.embedding import EmbeddingProvider

logger = structlog.get_logger()


class IndexingService:
    def __init__(
        self,
        store: PostgresStore,
        git: GitService,
        scanner: RepositoryScanner,
        chunker: SymbolAwareChunker,
        embedding_provider: EmbeddingProvider,
    ) -> None:
        self.store = store
        self.git = git
        self.scanner = scanner
        self.chunker = chunker
        self.embedding_provider = embedding_provider

    async def index(
        self,
        organization_id: UUID,
        repository_id: UUID,
        job_id: UUID | None = None,
    ) -> IndexResult:
        repository = await self.store.get_repository(organization_id, repository_id)
        snapshot = self.git.snapshot(repository_path=self._path(repository.local_path))
        version = await self.store.ensure_version(organization_id, repository_id, snapshot)
        counts = {
            "seen": 0,
            "indexed": 0,
            "reused": 0,
            "skipped": 0,
            "symbols": 0,
            "chunks": 0,
            "embedded": 0,
        }
        if job_id:
            await self.store.update_job(organization_id, job_id, status="running", progress=0.05)

        for scan_result in self.scanner.scan(self._path(repository.local_path)):
            counts["seen"] += 1
            document = scan_result.document
            if document is None:
                counts["skipped"] += 1
                continue
            reusable = await self.store.find_source_for_reuse(
                organization_id,
                repository_id,
                version.id,
                document.relative_path,
                document.content_hash,
            )
            if reusable:
                old_source_id, already_current = reusable
                if not already_current:
                    reused_symbols, reused_chunks = await self.store.copy_file_forward(
                        organization_id,
                        repository_id,
                        version.id,
                        old_source_id,
                    )
                    counts["symbols"] += reused_symbols
                    counts["chunks"] += reused_chunks
                counts["reused"] += 1
                continue
            candidates = self.chunker.chunk(document)
            cached = await self.store.cached_embeddings(
                organization_id,
                repository_id,
                tuple(item.content_hash for item in candidates),
                self.embedding_provider.name,
            )
            missing = [item for item in candidates if item.content_hash not in cached]
            fresh_vectors = await self.embedding_provider.embed([item.content for item in missing])
            cached.update(
                {
                    item.content_hash: vector
                    for item, vector in zip(missing, fresh_vectors, strict=True)
                }
            )
            embeddings = [cached[item.content_hash] for item in candidates]
            symbols_count, chunks_count = await self.store.persist_document(
                organization_id,
                repository_id,
                version.id,
                document,
                candidates,
                embeddings,
                self.embedding_provider.name,
            )
            counts["indexed"] += 1
            counts["symbols"] += symbols_count
            counts["chunks"] += chunks_count
            counts["embedded"] += len(missing)

        await self.store.activate_version(
            organization_id,
            repository_id,
            version.id,
            snapshot.branch,
        )
        result = IndexResult(
            repository_id=repository_id,
            repository_version_id=version.id,
            commit_sha=snapshot.commit_sha,
            files_seen=counts["seen"],
            files_indexed=counts["indexed"],
            files_reused=counts["reused"],
            files_skipped=counts["skipped"],
            symbols_indexed=counts["symbols"],
            chunks_indexed=counts["chunks"],
            chunks_embedded=counts["embedded"],
        )
        if job_id:
            await self.store.update_job(
                organization_id,
                job_id,
                status="succeeded",
                progress=1.0,
                result_json={
                    "repository_id": str(result.repository_id),
                    "repository_version_id": str(result.repository_version_id),
                    "commit_sha": result.commit_sha,
                    "files_seen": result.files_seen,
                    "files_indexed": result.files_indexed,
                    "files_reused": result.files_reused,
                    "files_skipped": result.files_skipped,
                    "symbols_indexed": result.symbols_indexed,
                    "chunks_indexed": result.chunks_indexed,
                    "chunks_embedded": result.chunks_embedded,
                },
            )
        await logger.ainfo("repository_indexed", **counts, commit_sha=snapshot.commit_sha)
        return result

    @staticmethod
    def _path(value: str) -> Path:
        return Path(value)
