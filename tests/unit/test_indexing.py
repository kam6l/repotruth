from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

from prooflayer.domain.models import GitSnapshot, ParsedDocument, ParsedSymbol
from prooflayer.infrastructure.files import FileScanResult
from prooflayer.parsing.chunker import SymbolAwareChunker
from prooflayer.services.indexing import IndexingService


class FakeStore:
    def __init__(self, cached_hash: str, cached_vector: list[float]) -> None:
        self.cached_hash = cached_hash
        self.cached_vector = cached_vector
        self.persisted_embeddings: list[list[float]] = []
        self.activated = False

    async def get_repository(self, _organization_id: UUID, repository_id: UUID) -> object:
        return SimpleNamespace(id=repository_id, local_path=".")

    async def ensure_version(
        self, _organization_id: UUID, _repository_id: UUID, _snapshot: GitSnapshot
    ) -> object:
        return SimpleNamespace(id=UUID(int=3))

    async def find_source_for_reuse(self, *_args: object) -> None:
        return None

    async def cached_embeddings(
        self,
        _organization_id: UUID,
        _repository_id: UUID,
        _content_hashes: tuple[str, ...],
        _embedding_model: str,
    ) -> dict[str, list[float]]:
        return {self.cached_hash: self.cached_vector}

    async def persist_document(
        self,
        _organization_id: UUID,
        _repository_id: UUID,
        _repository_version_id: UUID,
        document: ParsedDocument,
        chunks: tuple[object, ...],
        embeddings: list[list[float]],
        _embedding_provider: str,
    ) -> tuple[int, int]:
        self.persisted_embeddings = embeddings
        return len(document.symbols), len(chunks)

    async def activate_version(self, *_args: object) -> None:
        self.activated = True


class FakeGit:
    def snapshot(self, repository_path: Path) -> GitSnapshot:
        del repository_path
        return GitSnapshot(
            commit_sha="a" * 40,
            parent_sha=None,
            branch="main",
            author="test",
            committed_at=datetime.now(UTC),
            remote_url=None,
        )


class FakeScanner:
    def __init__(self, document: ParsedDocument) -> None:
        self.document = document

    def scan(self, _root: Path) -> list[FileScanResult]:
        return [FileScanResult(self.document)]


class RecordingEmbeddingProvider:
    name = "recording-v1"
    dimensions = 2

    def __init__(self) -> None:
        self.texts: list[str] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.texts.extend(texts)
        return [[0.0, 1.0] for _ in texts]


@pytest.mark.asyncio
async def test_changed_file_reuses_unchanged_symbol_embedding() -> None:
    content = "def first():\n    return 1\n\ndef second():\n    return 2\n"
    document = ParsedDocument(
        path=Path("service.py"),
        relative_path="service.py",
        language="python",
        content_hash="file-hash",
        content=content,
        symbols=(
            ParsedSymbol("function", "first", "first", 1, 2),
            ParsedSymbol("function", "second", "second", 4, 5),
        ),
    )
    chunker = SymbolAwareChunker()
    chunks = chunker.chunk(document)
    store = FakeStore(chunks[0].content_hash, [1.0, 0.0])
    provider = RecordingEmbeddingProvider()
    service = IndexingService(  # type: ignore[arg-type]
        store=store,
        git=FakeGit(),
        scanner=FakeScanner(document),
        chunker=chunker,
        embedding_provider=provider,
    )

    result = await service.index(UUID(int=1), UUID(int=2))

    assert provider.texts == [chunks[1].content]
    assert store.persisted_embeddings == [[1.0, 0.0], [0.0, 1.0]]
    assert result.chunks_embedded == 1
    assert store.activated is True
