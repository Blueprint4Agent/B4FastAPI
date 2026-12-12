from datetime import timedelta

from redis.asyncio import Redis

from ..repository import LoginAttemptRepository


class RedisLoginAttemptRepository(LoginAttemptRepository):
    def __init__(self, client: Redis, minutes: int):
        self._client = client
        self._expiry = timedelta(minutes=minutes)

    async def count(self, ip: str) -> int:
        return int(await self._client.get(f"login_fail:{ip}") or 0)

    async def ttl(self, ip: str) -> int:
        return await self._client.ttl(f"login_fail:{ip}")

    async def increment(self, ip: str) -> int:
        key = f"login_fail:{ip}"
        count = await self._client.incr(key)
        if count == 1:
            await self._client.expire(key, self._expiry)
        return count

    async def clear(self, ip: str) -> None:
        await self._client.delete(f"login_fail:{ip}")
