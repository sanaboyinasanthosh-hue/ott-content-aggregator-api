from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.core.cache import CacheService, get_cache
from src.core.database import get_db
from src.models.user import User
from src.schemas.common import MessageResponse
from src.schemas.platform import PlatformCreate, PlatformResponse, PlatformUpdate
from src.services.catalog_service import (
    CatalogService,
    ConflictError,
    NotFoundError,
)

router = APIRouter(
    prefix="/api/v1/platforms",
    tags=["Platforms"],
)


@router.get("/", response_model=list[PlatformResponse])
async def list_platforms(
    active_only: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> list[PlatformResponse]:
    service = CatalogService(db)
    platforms = await service.list_platforms(active_only=active_only)
    return [PlatformResponse.model_validate(p) for p in platforms]


@router.get("/{platform_id}", response_model=PlatformResponse)
async def get_platform(
    platform_id: int,
    db: AsyncSession = Depends(get_db),
) -> PlatformResponse:
    service = CatalogService(db)
    try:
        platform = await service.get_platform(platform_id)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return PlatformResponse.model_validate(platform)


@router.post(
    "/",
    response_model=PlatformResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_platform(
    payload: PlatformCreate,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> PlatformResponse:
    service = CatalogService(db, cache=cache)
    try:
        platform = await service.create_platform(payload)
    except ConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    return PlatformResponse.model_validate(platform)


@router.put("/{platform_id}", response_model=PlatformResponse)
async def update_platform(
    platform_id: int,
    payload: PlatformUpdate,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> PlatformResponse:
    service = CatalogService(db, cache=cache)
    try:
        platform = await service.update_platform(platform_id, payload)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    except ConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    return PlatformResponse.model_validate(platform)


@router.delete("/{platform_id}", response_model=MessageResponse)
async def delete_platform(
    platform_id: int,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> MessageResponse:
    service = CatalogService(db, cache=cache)
    try:
        await service.delete_platform(platform_id)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return MessageResponse(message=f"Platform {platform_id} deleted successfully")
