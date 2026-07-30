from __future__ import annotations

from uuid import UUID

from prooflayer.domain.models import Evidence
from prooflayer.infrastructure.store import PostgresStore, reciprocal_rank_fusion
from prooflayer.services.embedding import EmbeddingProvider


class RetrievalService:
    def __init__(
        self,
        store: PostgresStore,
        embedding_provider: EmbeddingProvider,
        rank_constant: int = 60,
    ) -> None:
        self.store = store
        self.embedding_provider = embedding_provider
        self.rank_constant = rank_constant

    async def retrieve(
        self,
        organization_id: UUID,
        repository_id: UUID,
        query: str,
        limit: int = 10,
    ) -> list[Evidence]:
        [query_vector] = await self.embedding_provider.embed([query])
        candidate_limit = max(limit * 2, 20)
        lexical = await self.store.lexical_search(
            organization_id, repository_id, query, candidate_limit
        )
        semantic = await self.store.semantic_search(
            organization_id, repository_id, query_vector, candidate_limit
        )
        return reciprocal_rank_fusion(
            lexical,
            semantic,
            rank_constant=self.rank_constant,
            limit=limit,
        )
