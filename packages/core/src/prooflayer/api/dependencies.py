from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request, status

from prooflayer.config import Settings
from prooflayer.infrastructure.store import PostgresStore
from prooflayer.services.answers import AnswerService
from prooflayer.services.context_packs import ContextPackService
from prooflayer.services.retrieval import RetrievalService


def get_settings_from_app(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def get_store(request: Request) -> PostgresStore:
    return cast(PostgresStore, request.app.state.store)


def get_retrieval(request: Request) -> RetrievalService:
    return cast(RetrievalService, request.app.state.retrieval)


def get_answers(request: Request) -> AnswerService:
    return cast(AnswerService, request.app.state.answers)


def get_context_packs(request: Request) -> ContextPackService:
    return cast(ContextPackService, request.app.state.context_packs)


def get_organization_id(
    request: Request,
    x_organization_id: Annotated[str | None, Header()] = None,
) -> UUID:
    settings: Settings = request.app.state.settings
    if settings.local_only:
        if x_organization_id is None:
            return settings.local_organization_id
        try:
            requested_id = UUID(x_organization_id)
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="X-Organization-ID must be a UUID",
            ) from error
        if requested_id != settings.local_organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="local-only mode permits only the configured local organization",
            )
        return requested_id
    if x_organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Organization-ID is required",
        )
    try:
        return UUID(x_organization_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Organization-ID must be a UUID",
        ) from error


OrganizationDep = Annotated[UUID, Depends(get_organization_id)]
StoreDep = Annotated[PostgresStore, Depends(get_store)]
RetrievalDep = Annotated[RetrievalService, Depends(get_retrieval)]
AnswersDep = Annotated[AnswerService, Depends(get_answers)]
ContextPacksDep = Annotated[ContextPackService, Depends(get_context_packs)]
