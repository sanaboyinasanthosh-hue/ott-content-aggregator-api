from collections.abc import AsyncGenerator
import fnmatch
from typing import Any

import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.api.endpoints.sync import get_session_factory
from src.core.cache import CacheService, get_cache
from src.core.database import get_db
from src.main import app
from src.models import Base
from src.services.sync_service import sync_job_store


class FakeAsyncRedis:
    """Minimal in-memory async Redis stub for deterministic cache testing."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = value
        return True

    async def scan_iter(self, match: str = "*") -> AsyncGenerator[str, None]:
        for key in list(self.store.keys()):
            if fnmatch.fnmatch(key, match):
                yield key

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if key in self.store:
                del self.store[key]
                removed += 1
        return removed

    async def aclose(self) -> None:
        self.store.clear()


@pytest.fixture
async def test_engine():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fks(dbapi_connection: Any, _: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def test_session_factory(test_engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


@pytest.fixture
def fake_redis() -> FakeAsyncRedis:
    return FakeAsyncRedis()


@pytest.fixture
def fake_cache(fake_redis: FakeAsyncRedis) -> CacheService:
    return CacheService(client=fake_redis, default_ttl=300)


@pytest.fixture
async def client(
    test_session_factory: async_sessionmaker[AsyncSession],
    fake_cache: CacheService,
) -> AsyncGenerator[httpx.AsyncClient, None]:
    sync_job_store.clear()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = lambda: fake_cache
    app.dependency_overrides[get_session_factory] = lambda: test_session_factory

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as async_client:
        yield async_client

    app.dependency_overrides.clear()
    sync_job_store.clear()


@pytest.fixture
async def auth_headers(client: httpx.AsyncClient) -> dict[str, str]:
    register_payload = {
        "username": "testuser",
        "email": "testuser@example.com",
        "password": "SecurePassword123",
    }
    reg_response = await client.post("/api/v1/auth/register", json=register_payload)
    assert reg_response.status_code == 201

    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "testuser@example.com",
            "password": "SecurePassword123",
        },
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
