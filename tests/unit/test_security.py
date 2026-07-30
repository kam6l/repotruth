from pathlib import Path

import pytest

from prooflayer.security import RepositoryPathPolicy, UnsafeRepositoryPath, redact_secrets


def test_repository_path_must_remain_under_allowed_root(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    policy = RepositoryPathPolicy((allowed.resolve(),))

    assert policy.validate(allowed) == allowed.resolve()
    with pytest.raises(UnsafeRepositoryPath, match="outside configured"):
        policy.validate(outside)


@pytest.mark.parametrize(
    "secret",
    [
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz",
        "password = abcdefghijklmnop",
        "ghp_" + "abcdefghijklmnopqrstuvwxyz",
        "-----BEGIN " + "PRIVATE KEY-----",
    ],
)
def test_secret_redaction(secret: str) -> None:
    redacted, changed = redact_secrets(secret)
    assert changed
    assert "[REDACTED]" in redacted
    assert secret not in redacted
