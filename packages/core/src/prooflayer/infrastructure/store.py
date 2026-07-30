from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Select, case, func, or_, select

from prooflayer.domain.models import (
    AnswerResult,
    ChunkCandidate,
    Evidence,
    GitSnapshot,
    ParsedDocument,
)
from prooflayer.infrastructure.database import (
    AnswerClaim,
    Chunk,
    ChunkEmbedding,
    Citation,
    CodeSymbol,
    Database,
    GeneratedAnswer,
    Job,
    QueryRun,
    Repository,
    RepositoryVersion,
    SourceFile,
)


class NotFoundError(LookupError):
    pass


class PostgresStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def create_repository(
        self, organization_id: UUID, path: Path, snapshot: GitSnapshot
    ) -> Repository:
        async with self.database.tenant_session(organization_id) as session:
            existing = await session.scalar(
                select(Repository).where(
                    Repository.organization_id == organization_id,
                    Repository.local_path == str(path),
                )
            )
            if existing is not None:
                return existing
            repository = Repository(
                id=uuid4(),
                organization_id=organization_id,
                name=path.name,
                local_path=str(path),
                remote_url=snapshot.remote_url,
                default_branch=snapshot.branch,
                current_ref=snapshot.branch,
            )
            session.add(repository)
            await session.flush()
            return repository

    async def list_repositories(self, organization_id: UUID) -> list[Repository]:
        async with self.database.tenant_session(organization_id) as session:
            result = await session.scalars(
                select(Repository).order_by(Repository.created_at.desc())
            )
            return list(result)

    async def get_repository(self, organization_id: UUID, repository_id: UUID) -> Repository:
        async with self.database.tenant_session(organization_id) as session:
            repository = await session.get(Repository, repository_id)
            if repository is None:
                raise NotFoundError("repository not found")
            return repository

    async def create_job(
        self,
        organization_id: UUID,
        kind: str,
        input_json: dict[str, object],
    ) -> Job:
        async with self.database.tenant_session(organization_id) as session:
            job = Job(
                id=uuid4(),
                organization_id=organization_id,
                kind=kind,
                status="queued",
                progress=0.0,
                input_json=input_json,
            )
            session.add(job)
            await session.flush()
            return job

    async def get_job(self, organization_id: UUID, job_id: UUID) -> Job:
        async with self.database.tenant_session(organization_id) as session:
            job = await session.get(Job, job_id)
            if job is None:
                raise NotFoundError("job not found")
            return job

    async def update_job(
        self,
        organization_id: UUID,
        job_id: UUID,
        *,
        status: str,
        progress: float,
        result_json: dict[str, object] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        async with self.database.tenant_session(organization_id) as session:
            job = await session.get(Job, job_id)
            if job is None:
                raise NotFoundError("job not found")
            job.status = status
            job.progress = progress
            job.result_json = result_json
            job.error_code = error_code
            job.error_message = error_message

    async def ensure_version(
        self,
        organization_id: UUID,
        repository_id: UUID,
        snapshot: GitSnapshot,
    ) -> RepositoryVersion:
        async with self.database.tenant_session(organization_id) as session:
            repository = await session.get(Repository, repository_id)
            if repository is None:
                raise NotFoundError("repository not found")
            version = await session.scalar(
                select(RepositoryVersion).where(
                    RepositoryVersion.repository_id == repository_id,
                    RepositoryVersion.commit_sha == snapshot.commit_sha,
                )
            )
            if version is None:
                version = RepositoryVersion(
                    id=uuid4(),
                    organization_id=organization_id,
                    repository_id=repository_id,
                    commit_sha=snapshot.commit_sha,
                    parent_commit_sha=snapshot.parent_sha,
                    branch=snapshot.branch,
                    author=snapshot.author,
                    committed_at=snapshot.committed_at,
                )
                session.add(version)
                await session.flush()
            repository.remote_url = snapshot.remote_url
            return version

    async def activate_version(
        self,
        organization_id: UUID,
        repository_id: UUID,
        repository_version_id: UUID,
        ref: str,
    ) -> None:
        async with self.database.tenant_session(organization_id) as session:
            repository = await session.get(Repository, repository_id)
            version = await session.get(RepositoryVersion, repository_version_id)
            if repository is None or version is None or version.repository_id != repository_id:
                raise NotFoundError("repository version not found")
            repository.current_version_id = repository_version_id
            repository.current_ref = ref

    async def find_source_for_reuse(
        self,
        organization_id: UUID,
        repository_id: UUID,
        repository_version_id: UUID,
        path: str,
        content_hash: str,
    ) -> tuple[UUID, bool] | None:
        async with self.database.tenant_session(organization_id) as session:
            row = (
                await session.execute(
                    select(SourceFile.id, SourceFile.repository_version_id)
                    .join(
                        RepositoryVersion,
                        RepositoryVersion.id == SourceFile.repository_version_id,
                    )
                    .where(
                        RepositoryVersion.repository_id == repository_id,
                        SourceFile.path == path,
                        SourceFile.content_hash == content_hash,
                    )
                    .order_by(
                        case(
                            (SourceFile.repository_version_id == repository_version_id, 0),
                            else_=1,
                        ),
                        RepositoryVersion.created_at.desc(),
                    )
                    .limit(1)
                )
            ).one_or_none()
            if row is None:
                return None
            return row.id, row.repository_version_id == repository_version_id

    async def persist_document(
        self,
        organization_id: UUID,
        repository_id: UUID,
        repository_version_id: UUID,
        document: ParsedDocument,
        chunks: tuple[ChunkCandidate, ...],
        embeddings: list[list[float]],
        embedding_provider: str,
    ) -> tuple[int, int]:
        if len(chunks) != len(embeddings):
            raise ValueError("each chunk must have one embedding")
        async with self.database.tenant_session(organization_id) as session:
            source = SourceFile(
                id=uuid4(),
                organization_id=organization_id,
                repository_version_id=repository_version_id,
                path=document.relative_path,
                language=document.language,
                content_hash=document.content_hash,
                content=document.content,
                byte_size=document.byte_size or len(document.content.encode()),
                redacted=document.redacted,
            )
            session.add(source)
            await session.flush()

            symbols_by_name: dict[str, CodeSymbol] = {}
            for parsed_symbol in document.symbols:
                symbol = CodeSymbol(
                    id=uuid4(),
                    organization_id=organization_id,
                    repository_version_id=repository_version_id,
                    source_file_id=source.id,
                    symbol_type=parsed_symbol.symbol_type,
                    name=parsed_symbol.name,
                    qualified_name=parsed_symbol.qualified_name,
                    start_line=parsed_symbol.start_line,
                    end_line=parsed_symbol.end_line,
                    metadata_json=parsed_symbol.metadata,
                )
                session.add(symbol)
                symbols_by_name[parsed_symbol.qualified_name] = symbol
            await session.flush()
            for parsed_symbol in document.symbols:
                if parsed_symbol.parent_qualified_name:
                    child = symbols_by_name[parsed_symbol.qualified_name]
                    parent = symbols_by_name.get(parsed_symbol.parent_qualified_name)
                    child.parent_symbol_id = parent.id if parent else None

            for candidate, vector in zip(chunks, embeddings, strict=True):
                chunk_symbol = (
                    symbols_by_name.get(candidate.qualified_name)
                    if candidate.qualified_name
                    else None
                )
                chunk = Chunk(
                    id=uuid4(),
                    organization_id=organization_id,
                    repository_id=repository_id,
                    repository_version_id=repository_version_id,
                    source_file_id=source.id,
                    code_symbol_id=chunk_symbol.id if chunk_symbol else None,
                    language=candidate.language,
                    symbol_type=candidate.symbol_type,
                    symbol_name=candidate.symbol_name,
                    qualified_name=candidate.qualified_name,
                    start_line=candidate.start_line,
                    end_line=candidate.end_line,
                    content_hash=candidate.content_hash,
                    content=candidate.content,
                    token_count=len(candidate.content.split()),
                )
                session.add(chunk)
                await session.flush()
                session.add(
                    ChunkEmbedding(
                        id=uuid4(),
                        organization_id=organization_id,
                        chunk_id=chunk.id,
                        provider="local",
                        model=embedding_provider,
                        dimensions=len(vector),
                        embedding=vector,
                    )
                )
            return len(document.symbols), len(chunks)

    async def cached_embeddings(
        self,
        organization_id: UUID,
        repository_id: UUID,
        content_hashes: tuple[str, ...],
        embedding_model: str,
    ) -> dict[str, list[float]]:
        if not content_hashes:
            return {}
        async with self.database.tenant_session(organization_id) as session:
            rows = (
                await session.execute(
                    select(Chunk.content_hash, ChunkEmbedding.embedding)
                    .join(ChunkEmbedding, ChunkEmbedding.chunk_id == Chunk.id)
                    .where(
                        Chunk.repository_id == repository_id,
                        Chunk.content_hash.in_(content_hashes),
                        ChunkEmbedding.model == embedding_model,
                    )
                )
            ).all()
            return {
                content_hash: [float(value) for value in embedding]
                for content_hash, embedding in rows
            }

    async def copy_file_forward(
        self,
        organization_id: UUID,
        repository_id: UUID,
        repository_version_id: UUID,
        source_file_id: UUID,
    ) -> tuple[int, int]:
        async with self.database.tenant_session(organization_id) as session:
            old_source = await session.get(SourceFile, source_file_id)
            if old_source is None:
                raise NotFoundError("source file for incremental reuse not found")
            new_source = SourceFile(
                id=uuid4(),
                organization_id=organization_id,
                repository_version_id=repository_version_id,
                path=old_source.path,
                language=old_source.language,
                content_hash=old_source.content_hash,
                content=old_source.content,
                byte_size=old_source.byte_size,
                redacted=old_source.redacted,
            )
            session.add(new_source)
            await session.flush()

            old_symbols = list(
                await session.scalars(
                    select(CodeSymbol)
                    .where(CodeSymbol.source_file_id == source_file_id)
                    .order_by(CodeSymbol.start_line, CodeSymbol.end_line.desc())
                )
            )
            symbol_ids: dict[UUID, UUID] = {}
            new_symbols: dict[UUID, CodeSymbol] = {}
            for old in old_symbols:
                new = CodeSymbol(
                    id=uuid4(),
                    organization_id=organization_id,
                    repository_version_id=repository_version_id,
                    source_file_id=new_source.id,
                    symbol_type=old.symbol_type,
                    name=old.name,
                    qualified_name=old.qualified_name,
                    start_line=old.start_line,
                    end_line=old.end_line,
                    metadata_json=old.metadata_json,
                )
                session.add(new)
                symbol_ids[old.id] = new.id
                new_symbols[old.id] = new
            for old in old_symbols:
                if old.parent_symbol_id is not None:
                    new_symbols[old.id].parent_symbol_id = symbol_ids.get(old.parent_symbol_id)

            old_chunks = list(
                await session.scalars(select(Chunk).where(Chunk.source_file_id == source_file_id))
            )
            for old_chunk in old_chunks:
                new_chunk = Chunk(
                    id=uuid4(),
                    organization_id=organization_id,
                    repository_id=repository_id,
                    repository_version_id=repository_version_id,
                    source_file_id=new_source.id,
                    code_symbol_id=symbol_ids.get(old_chunk.code_symbol_id)
                    if old_chunk.code_symbol_id
                    else None,
                    language=old_chunk.language,
                    symbol_type=old_chunk.symbol_type,
                    symbol_name=old_chunk.symbol_name,
                    qualified_name=old_chunk.qualified_name,
                    start_line=old_chunk.start_line,
                    end_line=old_chunk.end_line,
                    content_hash=old_chunk.content_hash,
                    content=old_chunk.content,
                    token_count=old_chunk.token_count,
                )
                session.add(new_chunk)
                await session.flush()
                old_embeddings = list(
                    await session.scalars(
                        select(ChunkEmbedding).where(ChunkEmbedding.chunk_id == old_chunk.id)
                    )
                )
                for old_embedding in old_embeddings:
                    session.add(
                        ChunkEmbedding(
                            id=uuid4(),
                            organization_id=organization_id,
                            chunk_id=new_chunk.id,
                            provider=old_embedding.provider,
                            model=old_embedding.model,
                            dimensions=old_embedding.dimensions,
                            embedding=old_embedding.embedding,
                        )
                    )
            return len(old_symbols), len(old_chunks)

    def _evidence_select(self) -> Select[Any]:
        return (
            select(
                Chunk.id.label("chunk_id"),
                Chunk.repository_id,
                Chunk.repository_version_id,
                Repository.name.label("repository_name"),
                RepositoryVersion.commit_sha,
                SourceFile.path.label("file_path"),
                Chunk.language,
                Chunk.start_line,
                Chunk.end_line,
                Chunk.content_hash,
                Chunk.content.label("excerpt"),
                Chunk.symbol_type,
                Chunk.symbol_name,
                Chunk.qualified_name,
            )
            .join(SourceFile, SourceFile.id == Chunk.source_file_id)
            .join(RepositoryVersion, RepositoryVersion.id == Chunk.repository_version_id)
            .join(Repository, Repository.id == Chunk.repository_id)
        )

    async def lexical_search(
        self,
        organization_id: UUID,
        repository_id: UUID,
        query: str,
        limit: int,
    ) -> list[Evidence]:
        async with self.database.tenant_session(organization_id) as session:
            ts_query = func.websearch_to_tsquery("simple", query)
            lexical_score = func.ts_rank_cd(
                func.to_tsvector("simple", Chunk.content), ts_query
            ) + case(
                (Chunk.symbol_name.ilike(f"%{query}%"), 1.0),
                (SourceFile.path.ilike(f"%{query}%"), 0.5),
                else_=0.0,
            )
            statement = (
                self._evidence_select()
                .add_columns(lexical_score.label("score"))
                .where(
                    Chunk.repository_id == repository_id,
                    Chunk.repository_version_id == Repository.current_version_id,
                    or_(
                        func.to_tsvector("simple", Chunk.content).op("@@")(ts_query),
                        Chunk.symbol_name.ilike(f"%{query}%"),
                        SourceFile.path.ilike(f"%{query}%"),
                    ),
                )
                .order_by(lexical_score.desc(), Chunk.id)
                .limit(limit)
            )
            rows = (await session.execute(statement)).mappings().all()
            return [
                self._row_to_evidence(row, lexical_rank=index, lexical_score=row["score"])
                for index, row in enumerate(rows, start=1)
            ]

    async def semantic_search(
        self,
        organization_id: UUID,
        repository_id: UUID,
        query_vector: list[float],
        limit: int,
    ) -> list[Evidence]:
        async with self.database.tenant_session(organization_id) as session:
            distance = ChunkEmbedding.embedding.cosine_distance(query_vector)
            statement = (
                self._evidence_select()
                .join(ChunkEmbedding, ChunkEmbedding.chunk_id == Chunk.id)
                .add_columns((1.0 - distance).label("score"))
                .where(
                    Chunk.repository_id == repository_id,
                    Chunk.repository_version_id == Repository.current_version_id,
                    (1.0 - distance) >= 0.12,
                )
                .order_by(distance, Chunk.id)
                .limit(limit)
            )
            rows = (await session.execute(statement)).mappings().all()
            return [
                self._row_to_evidence(row, semantic_rank=index, semantic_score=row["score"])
                for index, row in enumerate(rows, start=1)
            ]

    @staticmethod
    def _row_to_evidence(
        row: Any,
        *,
        lexical_rank: int | None = None,
        semantic_rank: int | None = None,
        lexical_score: float | None = None,
        semantic_score: float | None = None,
    ) -> Evidence:
        return Evidence(
            chunk_id=row["chunk_id"],
            repository_id=row["repository_id"],
            repository_version_id=row["repository_version_id"],
            repository_name=row["repository_name"],
            commit_sha=row["commit_sha"],
            file_path=row["file_path"],
            language=row["language"],
            start_line=row["start_line"],
            end_line=row["end_line"],
            content_hash=row["content_hash"],
            excerpt=row["excerpt"],
            symbol_type=row["symbol_type"],
            symbol_name=row["symbol_name"],
            qualified_name=row["qualified_name"],
            lexical_rank=lexical_rank,
            semantic_rank=semantic_rank,
            lexical_score=float(lexical_score) if lexical_score is not None else None,
            semantic_score=float(semantic_score) if semantic_score is not None else None,
        )

    async def source_excerpt(
        self,
        organization_id: UUID,
        chunk_id: UUID,
    ) -> tuple[str, int, int, str] | None:
        async with self.database.tenant_session(organization_id) as session:
            row = (
                await session.execute(
                    select(
                        SourceFile.content,
                        Chunk.start_line,
                        Chunk.end_line,
                        RepositoryVersion.commit_sha,
                    )
                    .join(Chunk, Chunk.source_file_id == SourceFile.id)
                    .join(
                        RepositoryVersion,
                        RepositoryVersion.id == Chunk.repository_version_id,
                    )
                    .where(Chunk.id == chunk_id)
                )
            ).one_or_none()
            return tuple(row) if row else None

    async def save_answer(
        self,
        organization_id: UUID,
        repository_id: UUID,
        question: str,
        result: AnswerResult,
    ) -> UUID:
        async with self.database.tenant_session(organization_id) as session:
            run = QueryRun(
                id=uuid4(),
                organization_id=organization_id,
                repository_id=repository_id,
                question=question,
                retriever_configuration=result.retriever_configuration,
                latency_ms=result.latency_ms,
            )
            session.add(run)
            await session.flush()
            answer = GeneratedAnswer(
                id=uuid4(),
                organization_id=organization_id,
                query_run_id=run.id,
                answerability=result.answerability.value,
                answer=result.answer,
                confidence=result.confidence,
                model=result.model,
            )
            session.add(answer)
            await session.flush()
            for claim_text in result.claims:
                claim = AnswerClaim(
                    id=uuid4(),
                    organization_id=organization_id,
                    answer_id=answer.id,
                    claim=claim_text,
                    claim_type="repository_fact",
                    status="supported" if result.citations else "unverified",
                    confidence=result.confidence,
                )
                session.add(claim)
                await session.flush()
                for citation_result in result.citations:
                    evidence = citation_result.evidence
                    session.add(
                        Citation(
                            id=uuid4(),
                            organization_id=organization_id,
                            answer_claim_id=claim.id,
                            chunk_id=evidence.chunk_id,
                            commit_sha=evidence.commit_sha,
                            file_path=evidence.file_path,
                            start_line=evidence.start_line,
                            end_line=evidence.end_line,
                            content_hash=evidence.content_hash,
                            excerpt=evidence.excerpt,
                            validated=citation_result.valid,
                            validation_error=citation_result.validation_error,
                        )
                    )
            return answer.id


def reciprocal_rank_fusion(
    lexical: list[Evidence],
    semantic: list[Evidence],
    *,
    rank_constant: int = 60,
    limit: int = 10,
) -> list[Evidence]:
    if rank_constant <= 0:
        raise ValueError("rank_constant must be positive")
    scores: dict[UUID, float] = {}
    evidence_by_id: dict[UUID, Evidence] = {}
    for results in (lexical, semantic):
        for rank, evidence in enumerate(results, start=1):
            scores[evidence.chunk_id] = scores.get(evidence.chunk_id, 0.0) + (
                1.0 / (rank_constant + rank)
            )
            if evidence.chunk_id in evidence_by_id:
                previous = evidence_by_id[evidence.chunk_id]
                evidence_by_id[evidence.chunk_id] = replace(
                    previous,
                    lexical_rank=previous.lexical_rank or evidence.lexical_rank,
                    semantic_rank=previous.semantic_rank or evidence.semantic_rank,
                    lexical_score=previous.lexical_score
                    if previous.lexical_score is not None
                    else evidence.lexical_score,
                    semantic_score=previous.semantic_score
                    if previous.semantic_score is not None
                    else evidence.semantic_score,
                )
            else:
                evidence_by_id[evidence.chunk_id] = evidence
    ordered = sorted(scores, key=lambda item: (-scores[item], str(item)))
    return [
        replace(evidence_by_id[chunk_id], fused_score=scores[chunk_id])
        for chunk_id in ordered[:limit]
    ]
