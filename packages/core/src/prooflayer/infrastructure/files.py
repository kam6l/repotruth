from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pathspec

from prooflayer.domain.models import ParsedDocument
from prooflayer.parsing.registry import ParserRegistry
from prooflayer.security import redact_secrets

DEFAULT_EXCLUSIONS = (
    ".git/",
    "node_modules/",
    "vendor/",
    "dist/",
    "build/",
    "coverage/",
    ".next/",
    "__pycache__/",
    ".venv/",
    "venv/",
    "target/",
    "bin/",
    "obj/",
    ".env",
    "*.pem",
    "*.key",
)


@dataclass(frozen=True, slots=True)
class FileScanResult:
    document: ParsedDocument | None
    skipped_reason: str | None = None


class RepositoryScanner:
    def __init__(self, parser_registry: ParserRegistry, max_file_bytes: int) -> None:
        self.parser_registry = parser_registry
        self.max_file_bytes = max_file_bytes

    def scan(self, root: Path) -> Iterator[FileScanResult]:
        spec = self._ignore_spec(root)
        for directory, names, files in os.walk(root, topdown=True, followlinks=False):
            directory_path = Path(directory)
            names[:] = [
                name
                for name in names
                if not (directory_path / name).is_symlink()
                and not spec.match_file(
                    (directory_path / name).relative_to(root).as_posix().rstrip("/") + "/"
                )
            ]
            for name in files:
                path = directory_path / name
                relative_path = path.relative_to(root).as_posix()
                if path.is_symlink() or spec.match_file(relative_path):
                    yield FileScanResult(None, "excluded")
                    continue
                language = self.parser_registry.language_for(path)
                if language is None:
                    yield FileScanResult(None, "unsupported")
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    yield FileScanResult(None, "unreadable")
                    continue
                if stat.st_size > self.max_file_bytes:
                    yield FileScanResult(None, "oversized")
                    continue
                raw = path.read_bytes()
                if b"\x00" in raw[:8192]:
                    yield FileScanResult(None, "binary")
                    continue
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError:
                    yield FileScanResult(None, "non_utf8")
                    continue
                redacted_text, redacted = redact_secrets(text)
                try:
                    symbols = self.parser_registry.parse(path, redacted_text, language)
                except SyntaxError, ValueError:
                    symbols = ()
                yield FileScanResult(
                    ParsedDocument(
                        path=path,
                        relative_path=relative_path,
                        language=language,
                        content_hash=hashlib.sha256(raw).hexdigest(),
                        content=redacted_text,
                        symbols=symbols,
                        redacted=redacted,
                        byte_size=len(raw),
                    )
                )

    @staticmethod
    def _ignore_spec(root: Path) -> pathspec.PathSpec:
        patterns = list(DEFAULT_EXCLUSIONS)
        for filename in (".gitignore", ".prooflayerignore"):
            ignore_file = root / filename
            if ignore_file.is_file():
                patterns.extend(
                    ignore_file.read_text(encoding="utf-8", errors="replace").splitlines()
                )
        return pathspec.PathSpec.from_lines("gitwildmatch", patterns)
