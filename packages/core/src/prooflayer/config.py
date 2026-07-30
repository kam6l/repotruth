from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="PROOFLAYER_",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "development"
    database_url: str = (
        "postgresql+asyncpg://application_user:application_password@localhost:55432/prooflayer"
    )
    migration_database_url: str = (
        "postgresql+asyncpg://migration_owner:migration_password@localhost:55432/prooflayer"
    )
    redis_url: str = "redis://localhost:56379/0"
    api_url: str = "http://localhost:8000"
    local_organization_id: UUID = UUID("00000000-0000-0000-0000-000000000001")
    local_only: bool = True
    log_level: str = "INFO"
    max_file_bytes: int = Field(default=1_048_576, ge=1_024, le=50_000_000)
    allowed_repository_roots: Annotated[tuple[Path, ...], NoDecode] = ()
    embedding_dimensions: Literal[384] = 384
    retrieval_limit: int = Field(default=10, ge=1, le=100)

    @field_validator("allowed_repository_roots", mode="before")
    @classmethod
    def split_roots(cls, value: object) -> object:
        if value in (None, "", ()):
            return (Path.cwd(),)
        if isinstance(value, str):
            separator = ";" if os.name == "nt" else ":"
            return tuple(Path(item) for item in value.split(separator) if item)
        return value

    @field_validator("allowed_repository_roots")
    @classmethod
    def resolve_roots(cls, roots: tuple[Path, ...]) -> tuple[Path, ...]:
        return tuple(root.resolve() for root in roots)


@lru_cache
def get_settings() -> Settings:
    return Settings()
