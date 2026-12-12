import time

import httpx
from redis.exceptions import RedisError

from src.core.cache import CacheService


async def _seed_catalog(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> dict[str, int]:
    action_id = (
        await client.post(
            "/api/v1/genres/", json={"name": "Action"}, headers=auth_headers
        )
    ).json()["id"]
    scifi_id = (
        await client.post(
            "/api/v1/genres/", json={"name": "Sci-Fi"}, headers=auth_headers
        )
    ).json()["id"]
    comedy_id = (
        await client.post(
            "/api/v1/genres/", json={"name": "Comedy"}, headers=auth_headers
        )
    ).json()["id"]

    netflix_id = (
        await client.post(
            "/api/v1/platforms/",
            json={"name": "Netflix", "website_url": "https://www.netflix.com"},
            headers=auth_headers,
        )
    ).json()["id"]
    hulu_id = (
        await client.post(
            "/api/v1/platforms/",
            json={"name": "Hulu", "website_url": "https://www.hulu.com"},
            headers=auth_headers,
        )
    ).json()["id"]

    titles = [
        {
            "name": "Inception",
            "description": "Dream heist thriller",
            "release_year": 2010,
            "duration_minutes": 148,
            "rating": 8.8,
            "title_type": "movie",
            "genre_ids": [action_id, scifi_id],
            "platform_ids": [netflix_id],
        },
        {
            "name": "The Dark Knight",
            "description": "Gotham vigilante vs Joker",
            "release_year": 2008,
            "duration_minutes": 152,
            "rating": 9.0,
            "title_type": "movie",
            "genre_ids": [action_id],
            "platform_ids": [netflix_id, hulu_id],
        },
        {
            "name": "Palm Springs",
            "description": "Time loop romantic comedy",
            "release_year": 2020,
            "duration_minutes": 90,
            "rating": 7.4,
            "title_type": "movie",
            "genre_ids": [comedy_id, scifi_id],
            "platform_ids": [hulu_id],
        },
        {
            "name": "Action Series 2010",
            "description": "Action show on Hulu",
            "release_year": 2010,
            "duration_minutes": 45,
            "rating": 8.2,
            "title_type": "show",
            "genre_ids": [action_id],
            "platform_ids": [hulu_id],
        },
    ]

    last_title_id = 0
    for payload in titles:
        res = await client.post("/api/v1/titles/", json=payload, headers=auth_headers)
        assert res.status_code == 201
        last_title_id = res.json()["id"]

    return {
        "action_id": action_id,
        "netflix_id": netflix_id,
        "last_title_id": last_title_id,
    }


async def test_simultaneous_filtering_and_redis_cache_invalidation(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    ids = await _seed_catalog(client, auth_headers)

    # Filter simultaneously by genre + release_year + platform
    query = "/api/v1/titles/search?genre=Action&release_year=2010&platform=Netflix"

    first_res = await client.get(query)
    assert first_res.status_code == 200
    assert first_res.headers["X-Cache"] == "MISS"
    first_body = first_res.json()
    assert first_body["cached"] is False
    assert first_body["total"] == 1
    assert first_body["items"][0]["name"] == "Inception"

    # Second identical call should hit Redis cache under 150ms
    start = time.perf_counter()
    second_res = await client.get(query)
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert second_res.status_code == 200
    assert second_res.headers["X-Cache"] == "HIT"
    assert second_res.json()["cached"] is True
    assert second_res.json()["items"][0]["name"] == "Inception"
    assert elapsed_ms < 150

    # Mutating catalog invalidates cache
    add_res = await client.post(
        "/api/v1/titles/",
        json={
            "name": "Salt",
            "description": "CIA spy action thriller",
            "release_year": 2010,
            "duration_minutes": 100,
            "rating": 6.5,
            "title_type": "movie",
            "genre_ids": [ids["action_id"]],
            "platform_ids": [ids["netflix_id"]],
        },
        headers=auth_headers,
    )
    assert add_res.status_code == 201

    after_write_res = await client.get(query)
    assert after_write_res.status_code == 200
    assert after_write_res.headers["X-Cache"] == "MISS"
    assert after_write_res.json()["total"] == 2


async def test_popular_top_action_movies_and_query_filters(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    await _seed_catalog(client, auth_headers)

    popular_url = "/api/v1/titles/popular?genre=Action&title_type=movie&limit=10"
    res1 = await client.get(popular_url)
    assert res1.status_code == 200
    assert res1.headers["X-Cache"] == "MISS"
    items = res1.json()["items"]
    assert [item["name"] for item in items] == ["The Dark Knight", "Inception"]

    res2 = await client.get(popular_url)
    assert res2.status_code == 200
    assert res2.headers["X-Cache"] == "HIT"
    assert res2.json()["cached"] is True

    # Keyword + year range + min_rating + ascending sort
    search_res = await client.get(
        "/api/v1/titles/search?q=time&min_year=2015&max_year=2025&min_rating=7.0&sort_by=name&sort_order=asc"
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["name"] == "Palm Springs"


async def test_cache_service_graceful_degradation_on_redis_error() -> None:
    class FailingRedis:
        async def get(self, key: str):
            raise RedisError("redis unavailable")

        async def set(self, key: str, value: str, ex: int | None = None):
            raise RedisError("redis unavailable")

        async def scan_iter(self, match: str = "*"):
            raise RedisError("redis unavailable")
            yield  # pragma: no cover

        async def aclose(self) -> None:
            raise RedisError("redis unavailable")

    cache = CacheService(client=FailingRedis())
    assert await cache.get_json("catalog:search:abc") is None
    await cache.set_json("catalog:search:abc", {"ok": True})
    assert await cache.invalidate_catalog() == 0
    await cache.close()
