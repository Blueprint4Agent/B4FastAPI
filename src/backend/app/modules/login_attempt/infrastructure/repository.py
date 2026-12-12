from collections.abc import Awaitable, Callable
from datetime import timedelta

from redis.asyncio import Redis

from ..repository import LoginAttemptRepository


class RedisLoginAttemptRepository(LoginAttemptRepository):
    def __init__(self, client: Callable[[], Awaitable[Redis]], minutes: int):
        self._get_client = client
        self._expiry = timedelta(minutes=minutes)

    async def count(self, ip: str) -> int:
        redis = await self._get_client()
        return int(await redis.get(f"login_fail:{ip}") or 0)

    async def ttl(self, ip: str) -> int:
        redis = await self._get_client()
        return await redis.ttl(f"login_fail:{ip}")

    async def increment(self, ip: str) -> int:
        key = f"login_fail:{ip}"
        redis = await self._get_client()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, self._expiry)
        return count

    async def clear(self, ip: str) -> None:
        redis = await self._get_client()
        await redis.delete(f"login_fail:{ip}")
