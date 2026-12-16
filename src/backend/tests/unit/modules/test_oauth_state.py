import asyncio
from unittest.mock import AsyncMock, Mock

import fakeredis.aioredis

from app.modules.auth.oauth.domain.entity import ProviderIdentity
from app.modules.auth.oauth.exceptions import InvalidState
from app.modules.auth.oauth.infrastructure.repository import RedisOAuthStateRepository
from app.modules.auth.oauth.module import OAuthModuleImpl


def test_only_one_callback_can_exchange_the_same_state():
    """Concurrent callbacks share the existing state key and only one reaches the provider."""

    async def scenario():
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        states = RedisOAuthStateRepository(AsyncMock(return_value=redis), 10)
        client = Mock()
        client.fetch_identity = AsyncMock(
            return_value=ProviderIdentity("id", "user@example.com", "Tester", True)
        )
        oauth = OAuthModuleImpl(states, client)
        state = await states.issue("google")
        assert 0 < await redis.ttl(f"oauth_state:{state}") <= 600
        results = await asyncio.gather(
            *(oauth.authenticate("google", "code", state, "https://example.com") for _ in range(2)),
            return_exceptions=True,
        )
        assert sum(isinstance(result, InvalidState) for result in results) == 1
        assert sum(getattr(result, "identifier", None) == "id" for result in results) == 1
        client.fetch_identity.assert_awaited_once()
        await redis.aclose()

    asyncio.run(scenario())
