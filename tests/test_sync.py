import httpx

from src.services.sync_service import run_catalog_sync_job, sync_job_store


async def test_background_sync_endpoint_and_idempotency(
    client: httpx.AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    # Unauthenticated request rejected
    unauth = await client.post("/api/v1/sync/catalog")
    assert unauth.status_code == 401

    # Prime a cached search query before sync to verify cache invalidation
    pre_search = await client.get("/api/v1/titles/search?genre=Action")
    assert pre_search.status_code == 200
    assert pre_search.json()["total"] == 0
    assert (
        await client.get("/api/v1/titles/search?genre=Action")
    ).headers["X-Cache"] == "HIT"

    # Trigger background sync (returns 202 Accepted immediately)
    sync_res = await client.post("/api/v1/sync/catalog", headers=auth_headers)
    assert sync_res.status_code == 202
    job_id = sync_res.json()["job_id"]
    assert sync_res.json()["status"] == "queued"

    # Verify job completed via status endpoint
    status_res = await client.get(f"/api/v1/sync/{job_id}", headers=auth_headers)
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["status"] == "completed"
    assert status_body["synced_titles"] == 5
    assert status_body["created_titles"] == 5
    assert status_body["updated_titles"] == 0

    # Cache was invalidated and synced Action titles are now searchable
    post_search = await client.get("/api/v1/titles/search?genre=Action")
    assert post_search.status_code == 200
    assert post_search.headers["X-Cache"] == "MISS"
    assert post_search.json()["total"] == 4

    # Running sync again is idempotent (updates rather than duplicating)
    second_sync = await client.post("/api/v1/sync/catalog", headers=auth_headers)
    assert second_sync.status_code == 202
    second_status = await client.get(
        f"/api/v1/sync/{second_sync.json()['job_id']}",
        headers=auth_headers,
    )
    assert second_status.json()["created_titles"] == 0
    assert second_status.json()["updated_titles"] == 5

    # Unknown job ID returns 404
    missing_job = await client.get("/api/v1/sync/nonexistent", headers=auth_headers)
    assert missing_job.status_code == 404


async def test_background_sync_handles_external_http_error(
    test_session_factory,
    fake_cache,
) -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=503, request=request)

    job = sync_job_store.create()
    await run_catalog_sync_job(
        job.job_id,
        session_factory=test_session_factory,
        cache=fake_cache,
        base_url="https://broken-ott.local",
        transport=httpx.MockTransport(failing_handler),
    )

    recorded = sync_job_store.get(job.job_id)
    assert recorded is not None
    assert recorded.status == "failed"
    assert recorded.error is not None
