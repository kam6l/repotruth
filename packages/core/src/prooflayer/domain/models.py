from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import UUID


class Answerability(StrEnum):
    ANSWERABLE = "answerable"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ClaimStatus(StrEnum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    CONTRADICTED = "contradicted"
    UNVERIFIED = "unverified"
    OUTDATED = "outdated"
    NOT_APPLICABLE = "not_applicable"
    REQUIRES_HUMAN_REVIEW = "requires_human_review"


@dataclass(frozen=True, slots=True)
class GitSnapshot:
    commit_sha: str
    parent_sha: str | None
    branch: str
    author: str
    committed_at: datetime
    remote_url: str | None


@dataclass(frozen=True, slots=True)
class ParsedSymbol:
    symbol_type: str
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    parent_qualified_name: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    path: Path
    relative_path: str
    language: str
    content_hash: str
    content: str
    symbols: tuple[ParsedSymbol, ...]
    redacted: bool = False
    byte_size: int = 0


@dataclass(frozen=True, slots=True)
class ChunkCandidate:
    content_hash: str
    content: str
    start_line: int
    end_line: int
    language: str
    symbol_type: str | None = None
    symbol_name: str | None = None
    qualified_name: str | None = None
    parent_qualified_name: str | None = None


@dataclass(frozen=True, slots=True)
class IndexResult:
    repository_id: UUID
    repository_version_id: UUID
    commit_sha: str
    files_seen: int
    files_indexed: int
    files_reused: int
    files_skipped: int
    symbols_indexed: int
    chunks_indexed: int
    chunks_embedded: int


@dataclass(frozen=True, slots=True)
class Evidence:
    chunk_id: UUID
    repository_id: UUID
    repository_version_id: UUID
    repository_name: str
    commit_sha: str
    file_path: str
    language: str
    start_line: int
    end_line: int
    content_hash: str
    excerpt: str
    symbol_type: str | None
    symbol_name: str | None
    qualified_name: str | None
    lexical_rank: int | None = None
    semantic_rank: int | None = None
    lexical_score: float | None = None
    semantic_score: float | None = None
    fused_score: float = 0.0


@dataclass(frozen=True, slots=True)
class CitationResult:
    evidence: Evidence
    valid: bool
    validation_error: str | None = None


@dataclass(frozen=True, slots=True)
class AnswerResult:
    answerability: Answerability
    answer: str
    confidence: float
    claims: tuple[str, ...]
    citations: tuple[CitationResult, ...]
    model: str
    retriever_configuration: dict[str, Any]
    latency_ms: float
