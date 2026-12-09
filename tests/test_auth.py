import httpx


async def test_register_and_login_flow(client: httpx.AsyncClient) -> None:
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "santhosh",
            "email": "Santhosh@Example.com",
            "password": "StrongPassword123",
        },
    )
    assert reg_res.status_code == 201
    user_body = reg_res.json()
    assert user_body["username"] == "santhosh"
    assert user_body["email"] == "santhosh@example.com"
    assert "hashed_password" not in user_body

    # Duplicate email (case-insensitive) should fail with 409
    dup_res = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "otheruser",
            "email": "santhosh@example.com",
            "password": "StrongPassword123",
        },
    )
    assert dup_res.status_code == 409

    # JSON login returns JWT access_token
    login_res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "santhosh@example.com",
            "password": "StrongPassword123",
        },
    )
    assert login_res.status_code == 200
    login_body = login_res.json()
    assert login_body["message"] == "Login successful"
    assert login_body["token_type"] == "bearer"
    assert login_body["access_token"]

    # Protected /me endpoint works with Bearer token
    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_body['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "santhosh@example.com"


async def test_oauth2_token_endpoint_and_invalid_credentials(
    client: httpx.AsyncClient,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.com",
            "password": "AlicePassword123",
        },
    )

    token_res = await client.post(
        "/api/v1/auth/token",
        data={
            "username": "alice@example.com",
            "password": "AlicePassword123",
        },
    )
    assert token_res.status_code == 200
    assert token_res.json()["token_type"] == "bearer"
    assert token_res.json()["access_token"]

    bad_token_res = await client.post(
        "/api/v1/auth/token",
        data={
            "username": "alice@example.com",
            "password": "WrongPassword",
        },
    )
    assert bad_token_res.status_code == 401

    bad_login_res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "nobody@example.com",
            "password": "AlicePassword123",
        },
    )
    assert bad_login_res.status_code == 401


async def test_auth_validation_and_protected_route_rejection(
    client: httpx.AsyncClient,
) -> None:
    # Invalid email + short password -> 422
    invalid_res = await client.post(
        "/api/v1/auth/register",
        json={"username": "ab", "email": "not-an-email", "password": "123"},
    )
    assert invalid_res.status_code == 422

    # Missing Bearer token -> 401
    unauth_res = await client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    # Invalid JWT token -> 401
    bad_jwt_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_jwt_res.status_code == 401
