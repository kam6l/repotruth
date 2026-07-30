from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class RepositoryCreate(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


class RepositoryResponse(BaseModel):
    id: UUID
    name: str
    local_path: str
    remote_url: str | None
    default_branch: str | None
    current_ref: str | None
    current_version_id: UUID | None
    created_at: datetime


class JobResponse(BaseModel):
    id: UUID
    kind: str
    status: str
    progress: float
    result: dict[str, Any] | None
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class SearchRequest(BaseModel):
    repository_id: UUID
    query: str = Field(min_length=1, max_length=4000)
    limit: int = Field(default=10, ge=1, le=50)


class EvidenceResponse(BaseModel):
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
    lexical_rank: int | None
    semantic_rank: int | None
    lexical_score: float | None
    semantic_score: float | None
    fused_score: float


class SearchResponse(BaseModel):
    query: str
    mode: Literal["hybrid_rrf"] = "hybrid_rrf"
    evidence: list[EvidenceResponse]


class ContextPackRequest(BaseModel):
    repository_id: UUID
    objective: str = Field(min_length=1, max_length=8000)
    token_budget: int = Field(default=6000, ge=512, le=128_000)
    limit: int = Field(default=30, ge=1, le=50)


class ContextPackEvidenceResponse(BaseModel):
    evidence_id: str
    label: str
    estimated_tokens: int
    evidence: EvidenceResponse


class ContextPackResponse(BaseModel):
    schema_version: Literal["1.0-draft"]
    capsule_id: str
    objective: str
    repository_id: UUID
    token_budget: int
    estimated_tokens: int
    candidate_count: int
    verified_count: int
    invalid_count: int
    duplicate_count: int
    budget_omitted_count: int
    truncated: bool
    generated_at: datetime
    instructions: list[str]
    evidence: list[ContextPackEvidenceResponse]
    markdown: str


class AskRequest(BaseModel):
    repository_id: UUID
    question: str = Field(min_length=1, max_length=8000)
    limit: int = Field(default=5, ge=1, le=20)


class CitationResponse(BaseModel):
    valid: bool
    validation_error: str | None
    evidence: EvidenceResponse


class AskResponse(BaseModel):
    answer_id: UUID
    answerability: str
    answer: str
    confidence: float
    claims: list[str]
    citations: list[CitationResponse]
    model: str
    retriever_configuration: dict[str, Any]
    latency_ms: float


class ErrorResponse(BaseModel):
    detail: str
