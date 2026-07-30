import math

import pytest

from prooflayer.services.embedding import LocalHashEmbeddingProvider


@pytest.mark.asyncio
async def test_local_embedding_is_deterministic_and_normalized() -> None:
    provider = LocalHashEmbeddingProvider(64)
    first, second = await provider.embed(["RotateRefreshToken", "RotateRefreshToken"])

    assert first == second
    assert len(first) == 64
    assert math.sqrt(sum(value * value for value in first)) == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_empty_embedding_is_zero_vector() -> None:
    provider = LocalHashEmbeddingProvider(32)
    [vector] = await provider.embed([""])
    assert vector == [0.0] * 32
