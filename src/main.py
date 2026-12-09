from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.endpoints.auth import router as auth_router
from src.api.endpoints.genres import router as genres_router
from src.api.endpoints.health import router as health_router
from src.api.endpoints.platforms import router as platforms_router
from src.api.endpoints.sync import router as sync_router
from src.api.endpoints.titles import router as titles_router
from src.core.cache import cache_service
from src.core.database import engine
from src.core.settings import settings
from src.schemas.common import RootResponse


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await cache_service.close()
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "A unified async API for discovering OTT movies and shows across "
        "streaming platforms, with JWT auth, Redis caching, and background sync."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
)


@app.get("/", response_model=RootResponse, tags=["Root"])
async def home() -> RootResponse:
    return RootResponse(
        message="Welcome to OTT Content Aggregator API",
        version=settings.APP_VERSION,
        docs_url="/docs",
    )


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(genres_router)
app.include_router(platforms_router)
app.include_router(titles_router)
app.include_router(sync_router)
