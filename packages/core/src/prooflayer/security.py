from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


class UnsafeRepositoryPath(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class RepositoryPathPolicy:
    allowed_roots: tuple[Path, ...]

    def validate(self, candidate: str | Path) -> Path:
        resolved = Path(candidate).expanduser().resolve(strict=True)
        if not resolved.is_dir():
            raise UnsafeRepositoryPath(f"repository path is not a directory: {resolved}")
        allowed = any(
            resolved == root or resolved.is_relative_to(root) for root in self.allowed_roots
        )
        if not allowed:
            raise UnsafeRepositoryPath("repository path is outside configured allowed roots")
        return resolved


_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(authorization\s*:\s*bearer)\s+[a-z0-9._~+/=-]{12,}"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\b(\s*[:=]\s*)[\"']?[a-z0-9_./+=-]{12,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\b(?:ghp|github_pat|sk_live|sk_test)_[A-Za-z0-9_-]{16,}\b"),
)


def redact_secrets(text: str) -> tuple[str, bool]:
    redacted = text
    changed = False
    for pattern in _SECRET_PATTERNS:
        replacement = (
            r"\1\2[REDACTED]"
            if pattern.groups >= 2
            else (r"\1 [REDACTED]" if pattern.groups == 1 else "[REDACTED]")
        )
        redacted, count = pattern.subn(replacement, redacted)
        changed = changed or count > 0
    return redacted, changed
