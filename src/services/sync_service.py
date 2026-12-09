from collections.abc import Callable
from datetime import UTC, datetime
import logging
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from src.core.cache import CacheService, cache_service
from src.core.database import AsyncSessionLocal
from src.core.settings import settings
from src.models.genre import Genre
from src.models.platform import Platform
from src.models.title import Title
from src.schemas.sync import SyncJobStatusResponse

logger = logging.getLogger(__name__)

MOCK_EXTERNAL_CATALOG: list[dict[str, Any]] = [
    {
        "name": "Inception",
        "description": "A skilled thief enters people's dreams to steal secrets.",
        "release_year": 2010,
        "duration_minutes": 148,
        "rating": 8.8,
        "title_type": "movie",
        "genres": ["Action", "Sci-Fi", "Thriller"],
        "platforms": [
            {"name": "Netflix", "website_url": "https://www.netflix.com"},
            {"name": "Prime Video", "website_url": "https://www.primevideo.com"},
        ],
    },
    {
        "name": "The Dark Knight",
        "description": "Batman faces the Joker in Gotham City.",
        "release_year": 2008,
        "duration_minutes": 152,
        "rating": 9.0,
        "title_type": "movie",
        "genres": ["Action", "Crime", "Drama"],
        "platforms": [
            {"name": "Netflix", "website_url": "https://www.netflix.com"},
            {"name": "Max", "website_url": "https://www.max.com"},
        ],
    },
    {
        "name": "Stranger Things",
        "description": "Supernatural mysteries unfold in the town of Hawkins.",
        "release_year": 2016,
        "duration_minutes": 50,
        "rating": 8.7,
        "title_type": "show",
        "genres": ["Sci-Fi", "Drama", "Mystery"],
        "platforms": [
            {"name": "Netflix", "website_url": "https://www.netflix.com"},
        ],
    },
    {
        "name": "Shogun",
        "description": "Political intrigue and samurai warfare in feudal Japan.",
        "release_year": 2024,
        "duration_minutes": 60,
        "rating": 8.9,
        "title_type": "show",
        "genres": ["Action", "Drama", "History"],
        "platforms": [
            {"name": "Hulu", "website_url": "https://www.hulu.com"},
            {"name": "Disney+", "website_url": "https://www.disneyplus.com"},
        ],
    },
    {
        "name": "Mad Max: Fury Road",
        "description": "High-octane desert chase across a post-apocalyptic wasteland.",
        "release_year": 2015,
        "duration_minutes": 120,
        "rating": 8.1,
        "title_type": "movie",
        "genres": ["Action", "Adventure", "Sci-Fi"],
        "platforms": [
            {"name": "Hulu", "website_url": "https://www.hulu.com"},
            {"name": "Prime Video", "website_url": "https://www.primevideo.com"},
        ],
    },
]


class SyncJobStore:
    """In-memory tracker for background catalog synchronization jobs."""

    def __init__(self) -> None:
        self._jobs: dict[str, SyncJobStatusResponse] = {}

    def create(self) -> SyncJobStatusResponse:
        job_id = uuid4().hex
        job = SyncJobStatusResponse(job_id=job_id, status="queued")
        self._jobs[job_id] = job
        return job

    def get(self, job_id: str) -> SyncJobStatusResponse | None:
        return self._jobs.get(job_id)

    def update(self, job_id: str, **fields: Any) -> SyncJobStatusResponse | None:
        current = self._jobs.get(job_id)
        if current is None:
            return None
        updated = current.model_copy(update=fields)
        self._jobs[job_id] = updated
        return updated

    def clear(self) -> None:
        self._jobs.clear()


sync_job_store = SyncJobStore()


def _mock_ott_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json={"items": MOCK_EXTERNAL_CATALOG},
            request=request,
        )

    return httpx.MockTransport(handler)


async def fetch_external_catalog(
    base_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, Any]]:
    """Fetch catalog items asynchronously from external OTT feeds using httpx."""
    target_base = base_url if base_url is not None else settings.EXTERNAL_SYNC_BASE_URL
    use_mock = not target_base and transport is None

    effective_transport = _mock_ott_transport() if use_mock else transport
    url = (
        f"{target_base.rstrip('/')}/catalog"
        if target_base
        else "https://mock-ott-feed.local/catalog"
    )

    async with httpx.AsyncClient(
        timeout=10.0,
        transport=effective_transport,
    ) as client:
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()

    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return payload["items"]
    if isinstance(payload, list):
        return payload
    return []


async def _get_or_create_genre(db: AsyncSession, name: str) -> Genre:
    normalized = name.strip()
    result = await db.execute(
        select(Genre).where(func.lower(Genre.name) == normalized.lower())
    )
    genre = result.scalar_one_or_none()
    if genre is None:
        genre = Genre(name=normalized)
        db.add(genre)
        await db.flush()
    return genre


async def _get_or_create_platform(
    db: AsyncSession,
    name: str,
    website_url: str | None = None,
) -> Platform:
    normalized = name.strip()
    result = await db.execute(
        select(Platform).where(func.lower(Platform.name) == normalized.lower())
    )
    platform = result.scalar_one_or_none()
    if platform is None:
        platform = Platform(
            name=normalized,
            website_url=website_url,
            is_active=True,
        )
        db.add(platform)
        await db.flush()
    return platform


async def sync_catalog_items(
    db: AsyncSession,
    items: list[dict[str, Any]],
) -> tuple[int, int]:
    """Upsert fetched OTT items idempotently; returns (created_count, updated_count)."""
    created_count = 0
    updated_count = 0

    for item in items:
        title_name = str(item["name"]).strip()
        release_year = int(item["release_year"])

        genres = [
            await _get_or_create_genre(db, genre_name)
            for genre_name in item.get("genres", [])
        ]

        platforms: list[Platform] = []
        for platform_entry in item.get("platforms", []):
            if isinstance(platform_entry, dict):
                platforms.append(
                    await _get_or_create_platform(
                        db,
                        name=str(platform_entry["name"]),
                        website_url=platform_entry.get("website_url"),
                    )
                )
            else:
                platforms.append(
                    await _get_or_create_platform(db, name=str(platform_entry))
                )

        existing_result = await db.execute(
            select(Title)
            .options(selectinload(Title.genres), selectinload(Title.platforms))
            .where(
                func.lower(Title.name) == title_name.lower(),
                Title.release_year == release_year,
            )
        )
        existing = existing_result.scalar_one_or_none()

        if existing is None:
            new_title = Title(
                name=title_name,
                description=item.get("description"),
                release_year=release_year,
                duration_minutes=item.get("duration_minutes"),
                rating=item.get("rating"),
                title_type=str(item.get("title_type", "movie")).lower(),
                genres=genres,
                platforms=platforms,
            )
            db.add(new_title)
            created_count += 1
        else:
            existing.description = item.get("description", existing.description)
            existing.duration_minutes = item.get(
                "duration_minutes", existing.duration_minutes
            )
            existing.rating = item.get("rating", existing.rating)
            existing.title_type = str(
                item.get("title_type", existing.title_type)
            ).lower()
            existing.genres = genres
            existing.platforms = platforms
            updated_count += 1

    await db.commit()
    return created_count, updated_count


async def run_catalog_sync_job(
    job_id: str,
    *,
    session_factory: Callable[[], AsyncSession] | async_sessionmaker[AsyncSession] = AsyncSessionLocal,
    cache: CacheService | None = cache_service,
    base_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """Background task entry point: fetch OTT feeds, upsert DB, invalidate Redis cache."""
    sync_job_store.update(job_id, status="running", started_at=datetime.now(UTC))
    try:
        items = await fetch_external_catalog(base_url=base_url, transport=transport)
        async with session_factory() as db:
            created, updated = await sync_catalog_items(db, items)
        if cache is not None:
            await cache.invalidate_catalog()
        sync_job_store.update(
            job_id,
            status="completed",
            completed_at=datetime.now(UTC),
            synced_titles=created + updated,
            created_titles=created,
            updated_titles=updated,
        )
    except Exception as error:
        logger.exception("Catalog sync job '%s' failed", job_id)
        sync_job_store.update(
            job_id,
            status="failed",
            completed_at=datetime.now(UTC),
            error=str(error),
        )
