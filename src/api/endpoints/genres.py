from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.core.cache import CacheService, get_cache
from src.core.database import get_db
from src.models.user import User
from src.schemas.common import MessageResponse
from src.schemas.genre import GenreCreate, GenreResponse, GenreUpdate
from src.services.catalog_service import (
    CatalogService,
    ConflictError,
    NotFoundError,
)

router = APIRouter(
    prefix="/api/v1/genres",
    tags=["Genres"],
)


@router.get("/", response_model=list[GenreResponse])
async def list_genres(
    db: AsyncSession = Depends(get_db),
) -> list[GenreResponse]:
    service = CatalogService(db)
    genres = await service.list_genres()
    return [GenreResponse.model_validate(g) for g in genres]


@router.get("/{genre_id}", response_model=GenreResponse)
async def get_genre(
    genre_id: int,
    db: AsyncSession = Depends(get_db),
) -> GenreResponse:
    service = CatalogService(db)
    try:
        genre = await service.get_genre(genre_id)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return GenreResponse.model_validate(genre)


@router.post(
    "/",
    response_model=GenreResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_genre(
    payload: GenreCreate,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> GenreResponse:
    service = CatalogService(db, cache=cache)
    try:
        genre = await service.create_genre(payload)
    except ConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    return GenreResponse.model_validate(genre)


@router.put("/{genre_id}", response_model=GenreResponse)
async def update_genre(
    genre_id: int,
    payload: GenreUpdate,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> GenreResponse:
    service = CatalogService(db, cache=cache)
    try:
        genre = await service.update_genre(genre_id, payload)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    except ConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    return GenreResponse.model_validate(genre)


@router.delete("/{genre_id}", response_model=MessageResponse)
async def delete_genre(
    genre_id: int,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> MessageResponse:
    service = CatalogService(db, cache=cache)
    try:
        await service.delete_genre(genre_id)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return MessageResponse(message=f"Genre {genre_id} deleted successfully")
