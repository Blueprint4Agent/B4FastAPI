from typing import Protocol

from redis.asyncio import Redis


class HashWriter(Protocol):
    def put(self, key: str, field: str, value: str) -> None:
        """Replace one field, raising OSError if storage is unavailable."""
        ...


class RedisSource(Protocol):
    async def __call__(self) -> Redis: ...
