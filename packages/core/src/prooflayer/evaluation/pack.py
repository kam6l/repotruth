from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class EvaluationCase(BaseModel):
    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    expected_files: tuple[str, ...] = ()
    expected_symbols: tuple[str, ...] = ()
    expected_claims: tuple[str, ...] = ()
    expected_behavior: str | None = None
    must_cite_source: bool = True


class EvaluationPack(BaseModel):
    name: str
    version: int
    repository: str | None = None
    cases: tuple[EvaluationCase, ...]


def load_evaluation_pack(path: Path) -> EvaluationPack:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    return EvaluationPack.model_validate(payload)
