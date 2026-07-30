from pathlib import Path

from prooflayer.parsing.markdown import MarkdownSymbolParser


def test_markdown_sections_keep_hierarchy_and_source_lines() -> None:
    content = """\
# Authentication

Overview.

## Rotation

Details.

## Expiry

More details.
"""
    symbols = MarkdownSymbolParser().parse(Path("README.md"), content)

    assert [(item.qualified_name, item.start_line, item.end_line) for item in symbols] == [
        ("Authentication", 1, 4),
        ("Authentication.Rotation", 5, 8),
        ("Authentication.Expiry", 9, 11),
    ]
