from __future__ import annotations

import time
from uuid import UUID

from prooflayer.domain.models import Answerability, AnswerResult
from prooflayer.infrastructure.store import PostgresStore
from prooflayer.services.citations import CitationService
from prooflayer.services.retrieval import RetrievalService


class AnswerService:
    def __init__(
        self,
        retrieval: RetrievalService,
        citations: CitationService,
        store: PostgresStore,
    ) -> None:
        self.retrieval = retrieval
        self.citations = citations
        self.store = store

    async def ask(
        self,
        organization_id: UUID,
        repository_id: UUID,
        question: str,
        limit: int = 5,
    ) -> tuple[UUID, AnswerResult]:
        started = time.perf_counter()
        evidence = await self.retrieval.retrieve(
            organization_id, repository_id, question, limit=limit
        )
        citation_results = tuple(
            [await self.citations.validate(organization_id, item) for item in evidence]
        )
        valid = tuple(item for item in citation_results if item.valid)
        if not valid:
            result = AnswerResult(
                answerability=Answerability.INSUFFICIENT_EVIDENCE,
                answer=(
                    "I could not verify this from the indexed repository and selected sources."
                ),
                confidence=0.0,
                claims=(),
                citations=(),
                model="deterministic-evidence-synthesis-v1",
                retriever_configuration={
                    "mode": "hybrid_rrf",
                    "rank_constant": self.retrieval.rank_constant,
                    "limit": limit,
                    "embedding": self.retrieval.embedding_provider.name,
                },
                latency_ms=(time.perf_counter() - started) * 1000,
            )
        else:
            primary = valid[0].evidence
            location = (
                primary.qualified_name
                or primary.symbol_name
                or f"{primary.file_path}:{primary.start_line}"
            )
            claim = (
                f"The strongest matching repository evidence is {location} in "
                f"{primary.file_path}, lines {primary.start_line}-{primary.end_line}, "
                f"at commit {primary.commit_sha}."
            )
            result = AnswerResult(
                answerability=Answerability.ANSWERABLE,
                answer=claim,
                confidence=min(0.99, 0.55 + len(valid) * 0.08),
                claims=(claim,),
                citations=valid,
                model="deterministic-evidence-synthesis-v1",
                retriever_configuration={
                    "mode": "hybrid_rrf",
                    "rank_constant": self.retrieval.rank_constant,
                    "limit": limit,
                    "embedding": self.retrieval.embedding_provider.name,
                },
                latency_ms=(time.perf_counter() - started) * 1000,
            )
        answer_id = await self.store.save_answer(organization_id, repository_id, question, result)
        return answer_id, result
