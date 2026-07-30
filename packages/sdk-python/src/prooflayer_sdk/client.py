from __future__ import annotations

from typing import Any, cast
from uuid import UUID

import httpx


class ProofLayerClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        organization_id: UUID | None = None,
    ) -> None:
        headers = {"X-Organization-ID": str(organization_id)} if organization_id else {}
        self._client = httpx.AsyncClient(base_url=base_url, headers=headers, timeout=30)

    async def close(self) -> None:
        await self._client.aclose()

    async def add_repository(self, path: str) -> dict[str, Any]:
        response = await self._client.post("/api/v1/repositories", json={"path": path})
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def search(self, repository_id: UUID, query: str, limit: int = 10) -> dict[str, Any]:
        response = await self._client.post(
            "/api/v1/search",
            json={"repository_id": str(repository_id), "query": query, "limit": limit},
        )
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def ask(self, repository_id: UUID, question: str) -> dict[str, Any]:
        response = await self._client.post(
            "/api/v1/ask",
            json={"repository_id": str(repository_id), "question": question},
        )
        response.raise_for_status()
        return cast(dict[str, Any], response.json())

    async def context_pack(
        self,
        repository_id: UUID,
        objective: str,
        *,
        token_budget: int = 6000,
        limit: int = 30,
    ) -> dict[str, Any]:
        response = await self._client.post(
            "/api/v1/context-packs",
            json={
                "repository_id": str(repository_id),
                "objective": objective,
                "token_budget": token_budget,
                "limit": limit,
            },
        )
        response.raise_for_status()
        return cast(dict[str, Any], response.json())
