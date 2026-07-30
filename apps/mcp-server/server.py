from __future__ import annotations

import os
from typing import Any, cast

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ProofLayer")
api_url = os.getenv("PROOFLAYER_API_URL", "http://localhost:8000")


async def _post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(base_url=api_url, timeout=60) as client:
        response = await client.post(path, json=payload)
        response.raise_for_status()
        return cast(dict[str, Any], response.json())


@mcp.tool()
async def search_code(repository_id: str, query: str, limit: int = 10) -> dict[str, Any]:
    """Read-only hybrid code search with immutable commit and exact-line provenance."""
    return await _post(
        "/api/v1/search",
        {"repository_id": repository_id, "query": query, "limit": limit},
    )


@mcp.tool()
async def ask_repository(repository_id: str, question: str) -> dict[str, Any]:
    """Create a stored answer only from validated repository evidence; may abstain."""
    return await _post(
        "/api/v1/ask",
        {"repository_id": repository_id, "question": question},
    )


@mcp.tool()
async def build_evidence_capsule(
    repository_id: str,
    objective: str,
    token_budget: int = 6000,
    limit: int = 30,
) -> dict[str, Any]:
    """Build verified, token-budgeted context for any local or hosted language model."""
    return await _post(
        "/api/v1/context-packs",
        {
            "repository_id": repository_id,
            "objective": objective,
            "token_budget": token_budget,
            "limit": limit,
        },
    )


if __name__ == "__main__":
    mcp.run()
