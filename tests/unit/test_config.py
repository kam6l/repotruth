import os
from pathlib import Path

from prooflayer.config import Settings


def test_repository_roots_accept_platform_delimited_environment_value() -> None:
    separator = ";" if os.name == "nt" else ":"
    value = separator.join((str(Path.cwd()), str(Path.cwd() / "examples")))
    settings = Settings(allowed_repository_roots=value)  # type: ignore[arg-type]
    assert settings.allowed_repository_roots == (
        Path.cwd().resolve(),
        (Path.cwd() / "examples").resolve(),
    )
