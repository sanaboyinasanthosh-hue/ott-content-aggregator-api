import httpx
from sqlalchemy.exc import SQLAlchemyError

from src.core.database import get_db
from src.main import app


async def test_root_endpoint(client: httpx.AsyncClient) -> None:
    response = await client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Welcome to OTT Content Aggregator API"
    assert body["docs_url"] == "/docs"


async def test_health_endpoint(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "message": "OTT API is working",
    }


async def test_database_health_connected(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/database")
    assert response.status_code == 200
    assert response.json() == {
        "status": "connected",
        "database": "PostgreSQL",
    }


async def test_database_health_failure_returns_503(
    client: httpx.AsyncClient,
) -> None:
    class BrokenSession:
        async def execute(self, *args, **kwargs):
            raise SQLAlchemyError("connection refused")

    async def override_broken_db():
        yield BrokenSession()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_broken_db
    try:
        response = await client.get("/health/database")
        assert response.status_code == 503
        assert response.json()["detail"] == "Database connection failed"
    finally:
        if previous_override is not None:
            app.dependency_overrides[get_db] = previous_override
