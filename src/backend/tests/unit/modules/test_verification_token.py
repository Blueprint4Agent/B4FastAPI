import asyncio
from unittest.mock import AsyncMock

import fakeredis.aioredis
import pytest

from app.modules.auth.verification.exceptions import InvalidLink
from app.modules.auth.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.auth.verification.module import VerificationModuleImpl


@pytest.mark.parametrize("reset", [True, False])
def test_link_has_one_winner_and_rejects_replaced_tokens(reset):
    async def scenario():
        client = fakeredis.aioredis.FakeRedis(decode_responses=True)
        module = VerificationModuleImpl(
            RedisVerificationRepository(AsyncMock(return_value=client), 10, 5, secret="fixture")
        )
        issue = module.issue_reset if reset else module.issue
        consume = module.consume_reset if reset else module.consume_email
        first = await issue(123)
        results = await asyncio.gather(consume(first), consume(first), return_exceptions=True)
        assert results.count(123) == 1
        assert sum(isinstance(result, InvalidLink) for result in results) == 1
        old = await issue(123)
        new = await issue(123)
        with pytest.raises(InvalidLink):
            await consume(old)
        assert await consume(new) == 123
        with pytest.raises(InvalidLink):
            await consume(new)
        email = await module.issue(123)
        password = await module.issue_reset(123)
        with pytest.raises(InvalidLink):
            await module.consume_reset(email)
        await module.clear(123)
        with pytest.raises(InvalidLink):
            await module.consume_email(email)
        with pytest.raises(InvalidLink):
            await module.consume_reset(password)
        assert await client.dbsize() == 0
        await client.aclose()

    asyncio.run(scenario())
