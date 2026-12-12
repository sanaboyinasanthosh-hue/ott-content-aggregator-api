from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.api.dependencies import get_current_user
from src.core.cache import CacheService, get_cache
from src.core.database import AsyncSessionLocal
from src.models.user import User
from src.schemas.sync import SyncJobResponse, SyncJobStatusResponse
from src.services.sync_service import run_catalog_sync_job, sync_job_store

router = APIRouter(
    prefix="/api/v1/sync",
    tags=["Catalog Sync"],
)


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return AsyncSessionLocal


@router.post(
    "/catalog",
    response_model=SyncJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_catalog_sync(
    background_tasks: BackgroundTasks,
    cache: CacheService = Depends(get_cache),
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory),
    _: User = Depends(get_current_user),
) -> SyncJobResponse:
    """Queue an asynchronous background sync job to import titles from OTT platforms."""
    job = sync_job_store.create()
    background_tasks.add_task(
        run_catalog_sync_job,
        job.job_id,
        session_factory=session_factory,
        cache=cache,
    )
    return SyncJobResponse(
        job_id=job.job_id,
        status=job.status,
        message="Catalog synchronization started in background",
    )


@router.get(
    "/{job_id}",
    response_model=SyncJobStatusResponse,
)
async def get_sync_job_status(
    job_id: str,
    _: User = Depends(get_current_user),
) -> SyncJobStatusResponse:
    job = sync_job_store.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sync job '{job_id}' not found",
        )
    return job
