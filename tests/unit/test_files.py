from pathlib import Path

from prooflayer.infrastructure.files import RepositoryScanner
from prooflayer.parsing.registry import ParserRegistry


def test_scanner_honors_ignore_and_redacts_secrets(tmp_path: Path) -> None:
    (tmp_path / ".prooflayerignore").write_text("ignored.py\n", encoding="utf-8")
    (tmp_path / "ignored.py").write_text("def ignored(): pass\n", encoding="utf-8")
    (tmp_path / "safe.py").write_text(
        'API_KEY = "sk_test_1234567890abcdefghijkl"\ndef visible():\n    return API_KEY\n',
        encoding="utf-8",
    )
    binary = tmp_path / "binary.py"
    binary.write_bytes(b"\x00\x01")

    results = list(RepositoryScanner(ParserRegistry(), 1024).scan(tmp_path))
    documents = [item.document for item in results if item.document is not None]

    assert [item.relative_path for item in documents] == ["safe.py"]
    assert documents[0].redacted is True
    assert "sk_test_" not in documents[0].content
    assert "[REDACTED]" in documents[0].content
    reasons = {item.skipped_reason for item in results if item.document is None}
    assert {"excluded", "binary"} <= reasons


def test_scanner_skips_oversized_sources(tmp_path: Path) -> None:
    (tmp_path / "large.py").write_text("x" * 100, encoding="utf-8")
    [result] = list(RepositoryScanner(ParserRegistry(), 50).scan(tmp_path))
    assert result.document is None
    assert result.skipped_reason == "oversized"
