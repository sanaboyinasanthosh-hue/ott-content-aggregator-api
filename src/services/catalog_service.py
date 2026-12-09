from typing import Literal

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.cache import CacheService
from src.models.genre import Genre
from src.models.platform import Platform
from src.models.title import Title
from src.schemas.genre import GenreCreate, GenreUpdate
from src.schemas.platform import PlatformCreate, PlatformUpdate
from src.schemas.title import (
    PaginatedTitleResponse,
    TitleCreate,
    TitleResponse,
    TitleUpdate,
)

SortField = Literal["rating", "release_year", "name", "created_at"]
SortOrder = Literal["asc", "desc"]


class NotFoundError(Exception):
    """Raised when a requested domain entity does not exist."""


class ConflictError(Exception):
    """Raised when creating or updating violates a uniqueness constraint."""


class CatalogService:
    """Orchestrates CRUD, multi-filter search, and Redis caching for the OTT catalog."""

    def __init__(
        self,
        db: AsyncSession,
        cache: CacheService | None = None,
    ) -> None:
        self.db = db
        self.cache = cache

    async def _invalidate_cache(self) -> None:
        if self.cache is not None:
            await self.cache.invalidate_catalog()

    # -------------------------
    # Genre CRUD
    # -------------------------
    async def list_genres(self) -> list[Genre]:
        result = await self.db.execute(select(Genre).order_by(Genre.name.asc()))
        return list(result.scalars().all())

    async def get_genre(self, genre_id: int) -> Genre:
        result = await self.db.execute(select(Genre).where(Genre.id == genre_id))
        genre = result.scalar_one_or_none()
        if genre is None:
            raise NotFoundError(f"Genre with id {genre_id} not found")
        return genre

    async def create_genre(self, data: GenreCreate) -> Genre:
        genre = Genre(name=data.name, description=data.description)
        self.db.add(genre)
        try:
            await self.db.commit()
        except IntegrityError as error:
            await self.db.rollback()
            raise ConflictError(f"Genre '{data.name}' already exists") from error
        await self.db.refresh(genre)
        await self._invalidate_cache()
        return genre

    async def update_genre(self, genre_id: int, data: GenreUpdate) -> Genre:
        genre = await self.get_genre(genre_id)
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(genre, field, value)
        try:
            await self.db.commit()
        except IntegrityError as error:
            await self.db.rollback()
            raise ConflictError(f"Genre '{data.name}' already exists") from error
        await self.db.refresh(genre)
        await self._invalidate_cache()
        return genre

    async def delete_genre(self, genre_id: int) -> None:
        genre = await self.get_genre(genre_id)
        await self.db.delete(genre)
        await self.db.commit()
        await self._invalidate_cache()

    # -------------------------
    # Platform CRUD
    # -------------------------
    async def list_platforms(self, active_only: bool = False) -> list[Platform]:
        stmt = select(Platform).order_by(Platform.name.asc())
        if active_only:
            stmt = stmt.where(Platform.is_active.is_(True))
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_platform(self, platform_id: int) -> Platform:
        result = await self.db.execute(
            select(Platform).where(Platform.id == platform_id)
        )
        platform = result.scalar_one_or_none()
        if platform is None:
            raise NotFoundError(f"Platform with id {platform_id} not found")
        return platform

    async def create_platform(self, data: PlatformCreate) -> Platform:
        platform = Platform(
            name=data.name,
            website_url=str(data.website_url) if data.website_url else None,
            is_active=data.is_active,
        )
        self.db.add(platform)
        try:
            await self.db.commit()
        except IntegrityError as error:
            await self.db.rollback()
            raise ConflictError(f"Platform '{data.name}' already exists") from error
        await self.db.refresh(platform)
        await self._invalidate_cache()
        return platform

    async def update_platform(
        self, platform_id: int, data: PlatformUpdate
    ) -> Platform:
        platform = await self.get_platform(platform_id)
        updates = data.model_dump(exclude_unset=True)
        if "website_url" in updates and updates["website_url"] is not None:
            updates["website_url"] = str(updates["website_url"])
        for field, value in updates.items():
            setattr(platform, field, value)
        try:
            await self.db.commit()
        except IntegrityError as error:
            await self.db.rollback()
            raise ConflictError(f"Platform '{data.name}' already exists") from error
        await self.db.refresh(platform)
        await self._invalidate_cache()
        return platform

    async def delete_platform(self, platform_id: int) -> None:
        platform = await self.get_platform(platform_id)
        await self.db.delete(platform)
        await self.db.commit()
        await self._invalidate_cache()

    # -------------------------
    # Title CRUD
    # -------------------------
    async def _resolve_genres(self, genre_ids: list[int]) -> list[Genre]:
        unique_ids = list(dict.fromkeys(genre_ids))
        if not unique_ids:
            return []
        result = await self.db.execute(
            select(Genre).where(Genre.id.in_(unique_ids))
        )
        genres = list(result.scalars().all())
        found_ids = {g.id for g in genres}
        missing = [gid for gid in unique_ids if gid not in found_ids]
        if missing:
            raise NotFoundError(f"Genres not found for ids: {missing}")
        return genres

    async def _resolve_platforms(self, platform_ids: list[int]) -> list[Platform]:
        unique_ids = list(dict.fromkeys(platform_ids))
        if not unique_ids:
            return []
        result = await self.db.execute(
            select(Platform).where(Platform.id.in_(unique_ids))
        )
        platforms = list(result.scalars().all())
        found_ids = {p.id for p in platforms}
        missing = [pid for pid in unique_ids if pid not in found_ids]
        if missing:
            raise NotFoundError(f"Platforms not found for ids: {missing}")
        return platforms

    async def list_titles(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Title]:
        stmt = (
            select(Title)
            .options(selectinload(Title.genres), selectinload(Title.platforms))
            .order_by(Title.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_title(self, title_id: int) -> Title:
        stmt = (
            select(Title)
            .options(selectinload(Title.genres), selectinload(Title.platforms))
            .where(Title.id == title_id)
        )
        result = await self.db.execute(stmt)
        title = result.scalar_one_or_none()
        if title is None:
            raise NotFoundError(f"Title with id {title_id} not found")
        return title

    async def create_title(self, data: TitleCreate) -> Title:
        genres = await self._resolve_genres(data.genre_ids)
        platforms = await self._resolve_platforms(data.platform_ids)

        title = Title(
            name=data.name,
            description=data.description,
            release_year=data.release_year,
            duration_minutes=data.duration_minutes,
            rating=data.rating,
            title_type=data.title_type,
            genres=genres,
            platforms=platforms,
        )
        self.db.add(title)
        await self.db.commit()
        await self._invalidate_cache()
        return await self.get_title(title.id)

    async def update_title(self, title_id: int, data: TitleUpdate) -> Title:
        title = await self.get_title(title_id)
        updates = data.model_dump(exclude_unset=True)

        genre_ids = updates.pop("genre_ids", None)
        platform_ids = updates.pop("platform_ids", None)

        for field, value in updates.items():
            setattr(title, field, value)

        if genre_ids is not None:
            title.genres = await self._resolve_genres(genre_ids)
        if platform_ids is not None:
            title.platforms = await self._resolve_platforms(platform_ids)

        await self.db.commit()
        await self._invalidate_cache()
        return await self.get_title(title.id)

    async def delete_title(self, title_id: int) -> None:
        title = await self.get_title(title_id)
        await self.db.delete(title)
        await self.db.commit()
        await self._invalidate_cache()

    # -------------------------
    # Advanced Search & Redis Caching
    # -------------------------
    async def search_titles(
        self,
        *,
        q: str | None = None,
        genre: str | None = None,
        genre_id: int | None = None,
        platform: str | None = None,
        platform_id: int | None = None,
        release_year: int | None = None,
        min_year: int | None = None,
        max_year: int | None = None,
        title_type: str | None = None,
        min_rating: float | None = None,
        sort_by: SortField = "rating",
        sort_order: SortOrder = "desc",
        limit: int = 20,
        offset: int = 0,
        cache_namespace: str = "search",
    ) -> tuple[PaginatedTitleResponse, bool]:
        cache_params = {
            "q": q.strip().lower() if q else None,
            "genre": genre.strip().lower() if genre else None,
            "genre_id": genre_id,
            "platform": platform.strip().lower() if platform else None,
            "platform_id": platform_id,
            "release_year": release_year,
            "min_year": min_year,
            "max_year": max_year,
            "title_type": title_type.strip().lower() if title_type else None,
            "min_rating": min_rating,
            "sort_by": sort_by,
            "sort_order": sort_order,
            "limit": limit,
            "offset": offset,
        }

        cache_key = (
            self.cache.build_key(cache_namespace, cache_params)
            if self.cache is not None
            else None
        )

        if self.cache is not None and cache_key is not None:
            cached_payload = await self.cache.get_json(cache_key)
            if cached_payload is not None:
                cached_payload["cached"] = True
                return PaginatedTitleResponse.model_validate(cached_payload), True

        filters = []

        if q and q.strip():
            pattern = f"%{q.strip()}%"
            filters.append(
                or_(
                    Title.name.ilike(pattern),
                    Title.description.ilike(pattern),
                )
            )

        if genre and genre.strip():
            filters.append(
                Title.genres.any(func.lower(Genre.name) == genre.strip().lower())
            )
        if genre_id is not None:
            filters.append(Title.genres.any(Genre.id == genre_id))

        if platform and platform.strip():
            filters.append(
                Title.platforms.any(
                    func.lower(Platform.name) == platform.strip().lower()
                )
            )
        if platform_id is not None:
            filters.append(Title.platforms.any(Platform.id == platform_id))

        if release_year is not None:
            filters.append(Title.release_year == release_year)
        if min_year is not None:
            filters.append(Title.release_year >= min_year)
        if max_year is not None:
            filters.append(Title.release_year <= max_year)

        if title_type and title_type.strip():
            filters.append(
                func.lower(Title.title_type) == title_type.strip().lower()
            )
        if min_rating is not None:
            filters.append(Title.rating >= min_rating)

        count_stmt = select(func.count(Title.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        sort_column_map = {
            "rating": Title.rating,
            "release_year": Title.release_year,
            "name": Title.name,
            "created_at": Title.created_at,
        }
        sort_col = sort_column_map[sort_by]
        primary_order = (
            asc(sort_col).nulls_last()
            if sort_order == "asc"
            else desc(sort_col).nulls_last()
        )

        data_stmt = (
            select(Title)
            .options(selectinload(Title.genres), selectinload(Title.platforms))
            .order_by(primary_order, Title.id.desc())
            .limit(limit)
            .offset(offset)
        )
        if filters:
            data_stmt = data_stmt.where(*filters)

        result = await self.db.execute(data_stmt)
        titles = list(result.scalars().all())

        response_model = PaginatedTitleResponse(
            items=[TitleResponse.model_validate(t) for t in titles],
            total=total,
            limit=limit,
            offset=offset,
            cached=False,
        )

        if self.cache is not None and cache_key is not None:
            await self.cache.set_json(
                cache_key,
                response_model.model_dump(mode="json"),
            )

        return response_model, False

    async def get_popular_titles(
        self,
        *,
        genre: str | None = None,
        platform: str | None = None,
        title_type: str | None = None,
        limit: int = 10,
    ) -> tuple[PaginatedTitleResponse, bool]:
        """Return top-rated titles (e.g., Top 10 Action Movies), backed by Redis cache."""
        return await self.search_titles(
            genre=genre,
            platform=platform,
            title_type=title_type,
            sort_by="rating",
            sort_order="desc",
            limit=limit,
            offset=0,
            cache_namespace="popular",
        )
