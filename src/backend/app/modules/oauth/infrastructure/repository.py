import secrets
from datetime import timedelta

from app.config.runtime import oauth_config
from app.infrastructure.redis.interface import RedisSource

from ..repository import OAuthStateRepository


class RedisOAuthStateRepository(OAuthStateRepository):
    def __init__(self, client: RedisSource, minutes: int | None = None):
        self._client = client
        self._ttl = timedelta(
            minutes=oauth_config.OAUTH_STATE_EXPIRE_MINUTES if minutes is None else minutes
        )

    async def issue(self, provider: str) -> str:
        state = secrets.token_urlsafe(32)
        redis = await self._client()
        await redis.setex(f"oauth_state:{state}", self._ttl, provider)
        return state

    async def consume(self, state: str) -> str | None:
        redis = await self._client()
        return await redis.getdel(f"oauth_state:{state}")
