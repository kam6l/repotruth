import hashlib
from pathlib import Path

from prooflayer.domain.models import ParsedDocument, ParsedSymbol
from prooflayer.parsing.chunker import SymbolAwareChunker


def test_symbol_chunk_uses_complete_source_range() -> None:
    document = ParsedDocument(
        path=Path("service.py"),
        relative_path="service.py",
        language="python",
        content_hash="file-hash",
        content="x = 1\n\ndef operation():\n    return x\n",
        symbols=(
            ParsedSymbol(
                symbol_type="function",
                name="operation",
                qualified_name="operation",
                start_line=3,
                end_line=4,
            ),
        ),
    )

    [chunk] = SymbolAwareChunker().chunk(document)

    assert chunk.content == "def operation():\n    return x\n"
    assert (chunk.start_line, chunk.end_line) == (3, 4)
    assert chunk.content_hash == hashlib.sha256(chunk.content.encode()).hexdigest()


def test_fallback_chunking_overlaps_without_losing_lines() -> None:
    content = "".join(f"line {index}\n" for index in range(1, 13))
    document = ParsedDocument(
        path=Path("settings.toml"),
        relative_path="settings.toml",
        language="toml",
        content_hash="hash",
        content=content,
        symbols=(),
    )

    chunks = SymbolAwareChunker(fallback_lines=5, overlap_lines=2).chunk(document)

    assert [(item.start_line, item.end_line) for item in chunks] == [
        (1, 5),
        (4, 8),
        (7, 11),
        (10, 12),
    ]


def test_oversized_symbol_uses_bounded_overlapping_chunks() -> None:
    content = "".join(f"line {index}\n" for index in range(1, 13))
    document = ParsedDocument(
        path=Path("large.py"),
        relative_path="large.py",
        language="python",
        content_hash="hash",
        content=content,
        symbols=(
            ParsedSymbol(
                symbol_type="function",
                name="large",
                qualified_name="large",
                start_line=1,
                end_line=12,
            ),
        ),
    )

    chunks = SymbolAwareChunker(fallback_lines=5, overlap_lines=2).chunk(document)

    assert [(item.start_line, item.end_line) for item in chunks] == [
        (1, 5),
        (4, 8),
        (7, 11),
        (10, 12),
    ]
    assert all(item.qualified_name == "large" for item in chunks)
