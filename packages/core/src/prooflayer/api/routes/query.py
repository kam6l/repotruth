from __future__ import annotations

from fastapi import APIRouter

from prooflayer.api.dependencies import (
    AnswersDep,
    ContextPacksDep,
    OrganizationDep,
    RetrievalDep,
)
from prooflayer.api.schemas import (
    AskRequest,
    AskResponse,
    CitationResponse,
    ContextPackEvidenceResponse,
    ContextPackRequest,
    ContextPackResponse,
    EvidenceResponse,
    SearchRequest,
    SearchResponse,
)
from prooflayer.domain.models import Evidence

router = APIRouter(tags=["query"])


def _evidence_response(evidence: Evidence) -> EvidenceResponse:
    return EvidenceResponse(
        chunk_id=evidence.chunk_id,
        repository_id=evidence.repository_id,
        repository_version_id=evidence.repository_version_id,
        repository_name=evidence.repository_name,
        commit_sha=evidence.commit_sha,
        file_path=evidence.file_path,
        language=evidence.language,
        start_line=evidence.start_line,
        end_line=evidence.end_line,
        content_hash=evidence.content_hash,
        excerpt=evidence.excerpt,
        symbol_type=evidence.symbol_type,
        symbol_name=evidence.symbol_name,
        qualified_name=evidence.qualified_name,
        lexical_rank=evidence.lexical_rank,
        semantic_rank=evidence.semantic_rank,
        lexical_score=evidence.lexical_score,
        semantic_score=evidence.semantic_score,
        fused_score=evidence.fused_score,
    )


@router.post("/search", response_model=SearchResponse)
async def search(
    payload: SearchRequest,
    organization_id: OrganizationDep,
    retrieval: RetrievalDep,
) -> SearchResponse:
    evidence = await retrieval.retrieve(
        organization_id,
        payload.repository_id,
        payload.query,
        limit=payload.limit,
    )
    return SearchResponse(
        query=payload.query,
        evidence=[_evidence_response(item) for item in evidence],
    )


@router.post("/context-packs", response_model=ContextPackResponse)
async def create_context_pack(
    payload: ContextPackRequest,
    organization_id: OrganizationDep,
    context_packs: ContextPacksDep,
) -> ContextPackResponse:
    result = await context_packs.build(
        organization_id,
        payload.repository_id,
        payload.objective,
        token_budget=payload.token_budget,
        limit=payload.limit,
    )
    return ContextPackResponse(
        schema_version="1.0-draft",
        capsule_id=result.capsule_id,
        objective=result.objective,
        repository_id=result.repository_id,
        token_budget=result.token_budget,
        estimated_tokens=result.estimated_tokens,
        candidate_count=result.candidate_count,
        verified_count=result.verified_count,
        invalid_count=result.invalid_count,
        duplicate_count=result.duplicate_count,
        budget_omitted_count=result.budget_omitted_count,
        truncated=result.truncated,
        generated_at=result.generated_at,
        instructions=list(result.instructions),
        evidence=[
            ContextPackEvidenceResponse(
                evidence_id=item.evidence_id,
                label=item.label,
                estimated_tokens=item.estimated_tokens,
                evidence=_evidence_response(item.evidence),
            )
            for item in result.evidence
        ],
        markdown=result.markdown,
    )


@router.post("/ask", response_model=AskResponse)
async def ask(
    payload: AskRequest,
    organization_id: OrganizationDep,
    answers: AnswersDep,
) -> AskResponse:
    answer_id, result = await answers.ask(
        organization_id,
        payload.repository_id,
        payload.question,
        limit=payload.limit,
    )
    return AskResponse(
        answer_id=answer_id,
        answerability=result.answerability.value,
        answer=result.answer,
        confidence=result.confidence,
        claims=list(result.claims),
        citations=[
            CitationResponse(
                valid=item.valid,
                validation_error=item.validation_error,
                evidence=_evidence_response(item.evidence),
            )
            for item in result.citations
        ],
        model=result.model,
        retriever_configuration=result.retriever_configuration,
        latency_ms=result.latency_ms,
    )
