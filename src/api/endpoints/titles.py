from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_current_user
from src.core.cache import CacheService, get_cache
from src.core.database import get_db
from src.models.user import User
from src.schemas.common import MessageResponse
from src.schemas.title import (
    PaginatedTitleResponse,
    TitleCreate,
    TitleResponse,
    TitleType,
    TitleUpdate,
)
from src.services.catalog_service import (
    CatalogService,
    NotFoundError,
    SortField,
    SortOrder,
)

router = APIRouter(
    prefix="/api/v1/titles",
    tags=["Titles"],
)


@router.get("/", response_model=list[TitleResponse])
async def list_titles(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[TitleResponse]:
    service = CatalogService(db)
    titles = await service.list_titles(limit=limit, offset=offset)
    return [TitleResponse.model_validate(t) for t in titles]


@router.get("/search", response_model=PaginatedTitleResponse)
async def search_titles(
    response: Response,
    q: str | None = Query(default=None, description="Search in title name or description"),
    genre: str | None = Query(default=None, description="Filter by genre name"),
    genre_id: int | None = Query(default=None, ge=1),
    platform: str | None = Query(default=None, description="Filter by platform name"),
    platform_id: int | None = Query(default=None, ge=1),
    release_year: int | None = Query(default=None, ge=1888, le=2100),
    min_year: int | None = Query(default=None, ge=1888, le=2100),
    max_year: int | None = Query(default=None, ge=1888, le=2100),
    title_type: TitleType | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0.0, le=10.0),
    sort_by: SortField = Query(default="rating"),
    sort_order: SortOrder = Query(default="desc"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
) -> PaginatedTitleResponse:
    service = CatalogService(db, cache=cache)
    result, is_hit = await service.search_titles(
        q=q,
        genre=genre,
        genre_id=genre_id,
        platform=platform,
        platform_id=platform_id,
        release_year=release_year,
        min_year=min_year,
        max_year=max_year,
        title_type=title_type,
        min_rating=min_rating,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Cache"] = "HIT" if is_hit else "MISS"
    return result


@router.get("/popular", response_model=PaginatedTitleResponse)
async def get_popular_titles(
    response: Response,
    genre: str | None = Query(default=None, description="Optional genre filter (e.g., Action)"),
    platform: str | None = Query(default=None, description="Optional platform filter (e.g., Netflix)"),
    title_type: TitleType | None = Query(default=None, description="movie or show"),
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
) -> PaginatedTitleResponse:
    """Return top-rated titles (e.g., Top 10 Action Movies) with Redis caching."""
    service = CatalogService(db, cache=cache)
    result, is_hit = await service.get_popular_titles(
        genre=genre,
        platform=platform,
        title_type=title_type,
        limit=limit,
    )
    response.headers["X-Cache"] = "HIT" if is_hit else "MISS"
    return result


@router.get("/{title_id}", response_model=TitleResponse)
async def get_title(
    title_id: int,
    db: AsyncSession = Depends(get_db),
) -> TitleResponse:
    service = CatalogService(db)
    try:
        title = await service.get_title(title_id)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return TitleResponse.model_validate(title)


@router.post(
    "/",
    response_model=TitleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_title(
    payload: TitleCreate,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> TitleResponse:
    service = CatalogService(db, cache=cache)
    try:
        title = await service.create_title(payload)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return TitleResponse.model_validate(title)


@router.put("/{title_id}", response_model=TitleResponse)
async def update_title(
    title_id: int,
    payload: TitleUpdate,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> TitleResponse:
    service = CatalogService(db, cache=cache)
    try:
        title = await service.update_title(title_id, payload)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return TitleResponse.model_validate(title)


@router.delete("/{title_id}", response_model=MessageResponse)
async def delete_title(
    title_id: int,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
    _: User = Depends(get_current_user),
) -> MessageResponse:
    service = CatalogService(db, cache=cache)
    try:
        await service.delete_title(title_id)
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    return MessageResponse(message=f"Title {title_id} deleted successfully")
