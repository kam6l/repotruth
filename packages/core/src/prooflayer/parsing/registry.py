from __future__ import annotations

from pathlib import Path
from typing import ClassVar, Protocol

from prooflayer.domain.models import ParsedSymbol
from prooflayer.parsing.markdown import MarkdownSymbolParser
from prooflayer.parsing.python import PythonSymbolParser
from prooflayer.parsing.tree_sitter import GoSymbolParser, TypeScriptSymbolParser


class SymbolParser(Protocol):
    def parse(self, path: Path, content: str) -> tuple[ParsedSymbol, ...]: ...


class ParserRegistry:
    _languages: ClassVar[dict[str, str]] = {
        ".py": "python",
        ".go": "go",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".js": "javascript",
        ".jsx": "javascript",
        ".md": "markdown",
        ".markdown": "markdown",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".json": "json",
        ".toml": "toml",
        ".sql": "sql",
    }

    def language_for(self, path: Path) -> str | None:
        return self._languages.get(path.suffix.lower())

    def parse(self, path: Path, content: str, language: str) -> tuple[ParsedSymbol, ...]:
        parser: SymbolParser | None
        if language == "python":
            parser = PythonSymbolParser()
        elif language == "go":
            parser = GoSymbolParser()
        elif language in {"typescript", "javascript"}:
            parser = TypeScriptSymbolParser(language)
        elif language == "markdown":
            parser = MarkdownSymbolParser()
        else:
            parser = None
        return parser.parse(path, content) if parser else ()
