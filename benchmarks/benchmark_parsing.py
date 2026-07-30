from __future__ import annotations

import argparse
import time
from pathlib import Path

from prooflayer.infrastructure.files import RepositoryScanner
from prooflayer.parsing.registry import ParserRegistry


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--limit", type=int, default=1000)
    args = parser.parse_args()
    registry = ParserRegistry()
    scanner = RepositoryScanner(registry, max_file_bytes=10_000_000)
    files = 0
    symbols = 0
    bytes_read = 0
    started = time.perf_counter()
    for result in scanner.scan(args.root.resolve()):
        document = result.document
        if document is None:
            continue
        files += 1
        symbols += len(document.symbols)
        bytes_read += len(document.content.encode())
        if files >= args.limit:
            break
    duration = time.perf_counter() - started
    print(
        {
            "files": files,
            "symbols": symbols,
            "bytes": bytes_read,
            "seconds": round(duration, 6),
            "files_per_second": round(files / duration, 2) if duration else None,
        }
    )


if __name__ == "__main__":
    main()
