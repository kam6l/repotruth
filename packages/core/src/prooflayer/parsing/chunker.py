from __future__ import annotations

import hashlib

from prooflayer.domain.models import ChunkCandidate, ParsedDocument


class SymbolAwareChunker:
    def __init__(self, fallback_lines: int = 100, overlap_lines: int = 10) -> None:
        if fallback_lines <= overlap_lines:
            raise ValueError("fallback_lines must exceed overlap_lines")
        self.fallback_lines = fallback_lines
        self.overlap_lines = overlap_lines

    def chunk(self, document: ParsedDocument) -> tuple[ChunkCandidate, ...]:
        lines = document.content.splitlines(keepends=True)
        chunks: list[ChunkCandidate] = []
        for symbol in document.symbols:
            symbol_length = symbol.end_line - symbol.start_line + 1
            if symbol_length <= self.fallback_lines:
                ranges = [(symbol.start_line, symbol.end_line)]
            else:
                ranges = list(self._ranges(symbol.start_line, symbol.end_line))
            for start_line, end_line in ranges:
                content = "".join(lines[start_line - 1 : end_line])
                if not content.strip():
                    continue
                chunks.append(
                    ChunkCandidate(
                        content_hash=hashlib.sha256(content.encode()).hexdigest(),
                        content=content,
                        start_line=start_line,
                        end_line=end_line,
                        language=document.language,
                        symbol_type=symbol.symbol_type,
                        symbol_name=symbol.name,
                        qualified_name=symbol.qualified_name,
                        parent_qualified_name=symbol.parent_qualified_name,
                    )
                )

        if chunks:
            return tuple(chunks)

        for start_line, end_line in self._ranges(1, len(lines)):
            block = lines[start_line - 1 : end_line]
            if not "".join(block).strip():
                continue
            content = "".join(block)
            chunks.append(
                ChunkCandidate(
                    content_hash=hashlib.sha256(content.encode()).hexdigest(),
                    content=content,
                    start_line=start_line,
                    end_line=end_line,
                    language=document.language,
                )
            )
        return tuple(chunks)

    def _ranges(self, start_line: int, end_line: int) -> tuple[tuple[int, int], ...]:
        if end_line < start_line:
            return ()
        ranges: list[tuple[int, int]] = []
        step = self.fallback_lines - self.overlap_lines
        current = start_line
        while current <= end_line:
            block_end = min(current + self.fallback_lines - 1, end_line)
            ranges.append((current, block_end))
            if block_end == end_line:
                break
            current += step
        return tuple(ranges)
