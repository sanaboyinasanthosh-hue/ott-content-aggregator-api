import hashlib
import json
import logging
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from src.core.settings import settings

logger = logging.getLogger(__name__)

CATALOG_CACHE_PREFIX = "catalog"


class CacheService:
    """Async Redis caching wrapper with graceful fallback on connection failure."""

    def __init__(
        self,
        redis_url: str | None = None,
        default_ttl: int | None = None,
        client: Any | None = None,
    ) -> None:
        self._redis_url = redis_url or settings.REDIS_URL
        self._default_ttl = (
            default_ttl if default_ttl is not None else settings.CACHE_TTL_SECONDS
        )
        self._client: Any | None = client

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
        return self._client

    @staticmethod
    def build_key(namespace: str, params: dict[str, Any]) -> str:
        canonical = json.dumps(params, sort_keys=True, default=str)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
        return f"{CATALOG_CACHE_PREFIX}:{namespace}:{digest}"

    async def get_json(self, key: str) -> Any | None:
        try:
            raw = await self._get_client().get(key)
        except (RedisError, OSError) as error:
            logger.warning("Redis GET failed for key '%s': %s", key, error)
            return None

        if raw is None:
            return None

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    async def set_json(
        self,
        key: str,
        value: Any,
        ttl: int | None = None,
    ) -> None:
        effective_ttl = ttl if ttl is not None else self._default_ttl
        serialized = json.dumps(value, default=str)
        try:
            await self._get_client().set(key, serialized, ex=effective_ttl)
        except (RedisError, OSError) as error:
            logger.warning("Redis SET failed for key '%s': %s", key, error)

    async def invalidate_catalog(self) -> int:
        """Delete all cached catalog search/popular keys using non-blocking SCAN."""
        deleted = 0
        try:
            client = self._get_client()
            keys_batch: list[str] = []
            async for key in client.scan_iter(match=f"{CATALOG_CACHE_PREFIX}:*"):
                keys_batch.append(key)
                if len(keys_batch) >= 100:
                    deleted += int(await client.delete(*keys_batch))
                    keys_batch.clear()
            if keys_batch:
                deleted += int(await client.delete(*keys_batch))
        except (RedisError, OSError) as error:
            logger.warning("Redis invalidation failed: %s", error)
        return deleted

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except (RedisError, OSError, AttributeError):
                pass
            finally:
                self._client = None


cache_service = CacheService()


def get_cache() -> CacheService:
    return cache_service
