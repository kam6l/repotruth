from __future__ import annotations

from uuid import UUID

from arq.connections import ArqRedis
from fastapi import APIRouter, HTTPException, Request, status

from prooflayer.api.dependencies import OrganizationDep, StoreDep
from prooflayer.api.schemas import JobResponse, RepositoryCreate, RepositoryResponse
from prooflayer.infrastructure.database import Job, Repository
from prooflayer.infrastructure.git import GitCommandError, GitService
from prooflayer.infrastructure.store import NotFoundError
from prooflayer.security import RepositoryPathPolicy, UnsafeRepositoryPath

router = APIRouter(tags=["repositories"])


def _repository_response(repository: Repository) -> RepositoryResponse:
    return RepositoryResponse(
        id=repository.id,
        name=repository.name,
        local_path=repository.local_path,
        remote_url=repository.remote_url,
        default_branch=repository.default_branch,
        current_ref=repository.current_ref,
        current_version_id=repository.current_version_id,
        created_at=repository.created_at,
    )


@router.post(
    "/repositories",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_repository(
    payload: RepositoryCreate,
    request: Request,
    organization_id: OrganizationDep,
    store: StoreDep,
) -> RepositoryResponse:
    policy = RepositoryPathPolicy(request.app.state.settings.allowed_repository_roots)
    try:
        path = policy.validate(payload.path)
        snapshot = GitService().snapshot(path)
    except (UnsafeRepositoryPath, GitCommandError, OSError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    repository = await store.create_repository(organization_id, path, snapshot)
    return _repository_response(repository)


@router.get("/repositories", response_model=list[RepositoryResponse])
async def list_repositories(
    organization_id: OrganizationDep,
    store: StoreDep,
) -> list[RepositoryResponse]:
    repositories = await store.list_repositories(organization_id)
    return [_repository_response(item) for item in repositories]


@router.get("/repositories/{repository_id}", response_model=RepositoryResponse)
async def get_repository(
    repository_id: UUID,
    organization_id: OrganizationDep,
    store: StoreDep,
) -> RepositoryResponse:
    try:
        repository = await store.get_repository(organization_id, repository_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return _repository_response(repository)


@router.post(
    "/repositories/{repository_id}/index",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def index_repository(
    repository_id: UUID,
    request: Request,
    organization_id: OrganizationDep,
    store: StoreDep,
) -> JobResponse:
    try:
        await store.get_repository(organization_id, repository_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    job = await store.create_job(
        organization_id,
        "repository.index",
        {"repository_id": str(repository_id)},
    )
    redis: ArqRedis = request.app.state.redis
    queued = await redis.enqueue_job(
        "index_repository",
        str(organization_id),
        str(repository_id),
        str(job.id),
        _job_id=str(job.id),
    )
    if queued is None:
        await store.update_job(
            organization_id,
            job.id,
            status="failed",
            progress=0.0,
            error_code="queue_rejected",
            error_message="the indexing job could not be enqueued",
        )
        raise HTTPException(status_code=503, detail="indexing queue unavailable")
    return _job_response(job)


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    organization_id: OrganizationDep,
    store: StoreDep,
) -> JobResponse:
    try:
        job = await store.get_job(organization_id, job_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return _job_response(job)


def _job_response(job: Job) -> JobResponse:
    return JobResponse(
        id=job.id,
        kind=job.kind,
        status=job.status,
        progress=job.progress,
        result=job.result_json,
        error_code=job.error_code,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
