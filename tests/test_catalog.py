import httpx


async def test_genre_full_crud_and_validation(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    # Protected write without JWT fails with 401
    unauth = await client.post("/api/v1/genres/", json={"name": "Action"})
    assert unauth.status_code == 401

    # Create genre
    created = await client.post(
        "/api/v1/genres/",
        json={"name": "Action", "description": "High-energy movies and shows"},
        headers=auth_headers,
    )
    assert created.status_code == 201
    genre_id = created.json()["id"]

    # Duplicate name -> 409
    duplicate = await client.post(
        "/api/v1/genres/",
        json={"name": "Action"},
        headers=auth_headers,
    )
    assert duplicate.status_code == 409

    # List & get genre
    listed = await client.get("/api/v1/genres/")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = await client.get(f"/api/v1/genres/{genre_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Action"

    # Update genre
    updated = await client.put(
        f"/api/v1/genres/{genre_id}",
        json={"description": "Updated description"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated description"

    # Delete genre
    deleted = await client.delete(
        f"/api/v1/genres/{genre_id}",
        headers=auth_headers,
    )
    assert deleted.status_code == 200

    missing = await client.get(f"/api/v1/genres/{genre_id}")
    assert missing.status_code == 404


async def test_platform_full_crud_and_url_validation(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    # Invalid URL rejected by Pydantic -> 422
    bad_url = await client.post(
        "/api/v1/platforms/",
        json={"name": "Netflix", "website_url": "not-a-url"},
        headers=auth_headers,
    )
    assert bad_url.status_code == 422

    # Valid platform creation
    created = await client.post(
        "/api/v1/platforms/",
        json={
            "name": "Netflix",
            "website_url": "https://www.netflix.com",
            "is_active": True,
        },
        headers=auth_headers,
    )
    assert created.status_code == 201
    platform_id = created.json()["id"]

    # List active platforms
    active_list = await client.get("/api/v1/platforms/?active_only=true")
    assert active_list.status_code == 200
    assert len(active_list.json()) == 1

    # Update platform
    updated = await client.put(
        f"/api/v1/platforms/{platform_id}",
        json={"is_active": False},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False

    active_after = await client.get("/api/v1/platforms/?active_only=true")
    assert active_after.json() == []

    # Delete platform
    deleted = await client.delete(
        f"/api/v1/platforms/{platform_id}",
        headers=auth_headers,
    )
    assert deleted.status_code == 200

    missing = await client.get(f"/api/v1/platforms/{platform_id}")
    assert missing.status_code == 404


async def test_title_full_crud_with_relationships_and_validation(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    g_res = await client.post(
        "/api/v1/genres/",
        json={"name": "Sci-Fi"},
        headers=auth_headers,
    )
    p_res = await client.post(
        "/api/v1/platforms/",
        json={"name": "Prime Video", "website_url": "https://www.primevideo.com"},
        headers=auth_headers,
    )
    genre_id = g_res.json()["id"]
    platform_id = p_res.json()["id"]

    # Strict validation: invalid title_type, rating > 10, bad release_year -> 422
    bad_title = await client.post(
        "/api/v1/titles/",
        json={
            "name": "Broken Movie",
            "release_year": 1700,
            "rating": 15.0,
            "title_type": "podcast",
        },
        headers=auth_headers,
    )
    assert bad_title.status_code == 422

    # Nonexistent genre_id -> 404
    missing_rel = await client.post(
        "/api/v1/titles/",
        json={
            "name": "Interstellar",
            "release_year": 2014,
            "title_type": "movie",
            "genre_ids": [9999],
        },
        headers=auth_headers,
    )
    assert missing_rel.status_code == 404

    # Create valid title with genre & platform relationships
    created = await client.post(
        "/api/v1/titles/",
        json={
            "name": "Interstellar",
            "description": "Explorers travel through a wormhole in space.",
            "release_year": 2014,
            "duration_minutes": 169,
            "rating": 8.7,
            "title_type": "movie",
            "genre_ids": [genre_id],
            "platform_ids": [platform_id],
        },
        headers=auth_headers,
    )
    assert created.status_code == 201
    title_data = created.json()
    title_id = title_data["id"]
    assert title_data["genres"][0]["name"] == "Sci-Fi"
    assert title_data["platforms"][0]["name"] == "Prime Video"

    # List & get title
    listed = await client.get("/api/v1/titles/")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = await client.get(f"/api/v1/titles/{title_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Interstellar"

    # Update title
    updated = await client.put(
        f"/api/v1/titles/{title_id}",
        json={"rating": 9.1, "genre_ids": []},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["rating"] == 9.1
    assert updated.json()["genres"] == []

    # Delete title
    deleted = await client.delete(
        f"/api/v1/titles/{title_id}",
        headers=auth_headers,
    )
    assert deleted.status_code == 200

    assert (await client.get(f"/api/v1/titles/{title_id}")).status_code == 404
