import secrets
from collections.abc import Awaitable, Callable
from datetime import timedelta

from redis.asyncio import Redis
from redis.exceptions import WatchError


class OneTimeTokens:
    def __init__(self, client: Callable[[], Awaitable[Redis]], prefix: str, minutes: int):
        self._get_client = client
        self._prefix = prefix
        self._ttl = timedelta(minutes=minutes)

    def _index(self, user_id: int) -> str:
        return f"{self._prefix}_user_token:{user_id}"

    def _key(self, token: str) -> str:
        return f"{self._prefix}_token:{token}"

    async def issue(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        await self._replace(user_id, token)
        return token

    async def clear(self, user_id: int) -> None:
        await self._replace(user_id, None)

    async def _replace(self, user_id: int, token: str | None) -> None:
        index = self._index(user_id)
        redis = await self._get_client()
        for _ in range(8):
            async with redis.pipeline(transaction=True) as pipe:
                try:
                    await pipe.watch(index)
                    previous = await pipe.get(index)
                    pipe.multi()
                    if previous:
                        pipe.delete(self._key(previous))
                    if token is None:
                        pipe.delete(index)
                    else:
                        pipe.setex(self._key(token), self._ttl, str(user_id))
                        pipe.setex(index, self._ttl, token)
                    await pipe.execute()
                    return
                except WatchError:
                    continue
        raise RuntimeError("One-time token replacement contention")

    async def consume(self, token: str) -> int | None:
        key = self._key(token)
        redis = await self._get_client()
        for _ in range(8):
            async with redis.pipeline(transaction=True) as pipe:
                try:
                    await pipe.watch(key)
                    value = await pipe.get(key)
                    if value is None:
                        return None
                    try:
                        user_id = int(value)
                    except (TypeError, ValueError):
                        return None
                    index = self._index(user_id)
                    await pipe.watch(index)
                    if await pipe.get(index) != token:
                        return None
                    pipe.multi()
                    pipe.delete(key, index)
                    await pipe.execute()
                    return user_id
                except WatchError:
                    continue
        raise RuntimeError("One-time token consumption contention")
