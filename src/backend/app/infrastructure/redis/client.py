import asyncio
from collections.abc import Callable
from contextlib import suppress

import redis.asyncio as redis

from .config import RedisConfig


def _connect(config: RedisConfig) -> redis.Redis:
    if config.in_memory:
        import fakeredis.aioredis as fakeredis

        return fakeredis.FakeRedis(encoding="utf-8", decode_responses=True)
    return redis.from_url(config.url, encoding="utf-8", decode_responses=True)


class RedisClient:
    """Share one verified client for the lifetime of the application."""

    def __init__(self, config: Callable[[], RedisConfig]):
        self._config = config
        self._client: redis.Redis | None = None
        self._lock = asyncio.Lock()

    @property
    def is_open(self) -> bool:
        return self._client is not None

    async def get_client(self) -> redis.Redis:
        async with self._lock:
            if self._client is None:
                client = _connect(self._config())
                try:
                    await client.ping()
                except BaseException:
                    # Also release an unpublished pool if the startup timeout cancels PING.
                    with suppress(Exception):
                        await client.aclose()
                    raise
                self._client = client
            return self._client

    async def verify_startup(self) -> None:
        if self._client is None:
            await self.get_client()
        else:
            await self._client.ping()

    async def close(self) -> None:
        async with self._lock:
            client, self._client = self._client, None
            if client is not None:
                await client.aclose()
