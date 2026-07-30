import hashlib
from uuid import UUID

import pytest

from prooflayer.domain.models import Evidence
from prooflayer.services.citations import CitationService


class FakeStore:
    def __init__(self, content: str) -> None:
        self.content = content

    async def source_excerpt(
        self, _organization_id: UUID, _chunk_id: UUID
    ) -> tuple[str, int, int, str]:
        return self.content, 2, 3, "a" * 40


def evidence_for(excerpt: str) -> Evidence:
    return Evidence(
        chunk_id=UUID(int=1),
        repository_id=UUID(int=2),
        repository_version_id=UUID(int=3),
        repository_name="demo",
        commit_sha="a" * 40,
        file_path="auth.py",
        language="python",
        start_line=2,
        end_line=3,
        content_hash=hashlib.sha256(excerpt.encode()).hexdigest(),
        excerpt=excerpt,
        symbol_type="function",
        symbol_name="rotate",
        qualified_name="rotate",
    )


@pytest.mark.asyncio
async def test_citation_validation_matches_exact_lines_commit_and_hash() -> None:
    excerpt = "def rotate():\n    return True\n"
    service = CitationService(FakeStore("header\n" + excerpt))  # type: ignore[arg-type]

    result = await service.validate(UUID(int=9), evidence_for(excerpt))

    assert result.valid
    assert result.validation_error is None


@pytest.mark.asyncio
async def test_citation_validation_rejects_modified_excerpt() -> None:
    excerpt = "def rotate():\n    return True\n"
    service = CitationService(  # type: ignore[arg-type]
        FakeStore("header\ndef rotate():\n    return False\n")
    )

    result = await service.validate(UUID(int=9), evidence_for(excerpt))

    assert not result.valid
    assert result.validation_error == "excerpt does not match source lines"
