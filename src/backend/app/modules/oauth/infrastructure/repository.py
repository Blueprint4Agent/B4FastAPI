import secrets
from collections.abc import Awaitable, Callable
from datetime import timedelta

from redis.asyncio import Redis

from ..repository import OAuthStateRepository


class RedisOAuthStateRepository(OAuthStateRepository):
    def __init__(self, client: Callable[[], Awaitable[Redis]], minutes: int):
        self._client = client
        self._ttl = timedelta(minutes=minutes)

    async def issue(self, provider: str) -> str:
        state = secrets.token_urlsafe(32)
        redis = await self._client()
        await redis.setex(f"oauth_state:{state}", self._ttl, provider)
        return state

    async def consume(self, state: str) -> str | None:
        redis = await self._client()
        return await redis.getdel(f"oauth_state:{state}")
