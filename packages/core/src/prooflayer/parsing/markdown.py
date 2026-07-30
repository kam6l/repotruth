from __future__ import annotations

from pathlib import Path

from markdown_it import MarkdownIt

from prooflayer.domain.models import ParsedSymbol


class MarkdownSymbolParser:
    def __init__(self) -> None:
        self.parser = MarkdownIt("commonmark")

    def parse(self, _path: Path, content: str) -> tuple[ParsedSymbol, ...]:
        lines = content.splitlines()
        tokens = self.parser.parse(content)
        headings: list[tuple[int, int, str]] = []
        for index, token in enumerate(tokens):
            if token.type != "heading_open" or token.map is None:
                continue
            inline = tokens[index + 1] if index + 1 < len(tokens) else None
            title = inline.content.strip() if inline and inline.type == "inline" else "section"
            level = int(token.tag.removeprefix("h"))
            headings.append((token.map[0] + 1, level, title))

        result: list[ParsedSymbol] = []
        hierarchy: list[tuple[int, str]] = []
        for index, (start, level, title) in enumerate(headings):
            while hierarchy and hierarchy[-1][0] >= level:
                hierarchy.pop()
            parent = ".".join(item[1] for item in hierarchy) or None
            qualified = f"{parent}.{title}" if parent else title
            end = (
                headings[index + 1][0] - 1 if index + 1 < len(headings) else max(len(lines), start)
            )
            result.append(
                ParsedSymbol(
                    symbol_type="documentation_section",
                    name=title,
                    qualified_name=qualified,
                    start_line=start,
                    end_line=end,
                    parent_qualified_name=parent,
                    metadata={"heading_level": level},
                )
            )
            hierarchy.append((level, title))
        return tuple(result)
