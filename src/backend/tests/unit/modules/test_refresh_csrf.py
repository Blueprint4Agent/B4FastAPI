import asyncio
from unittest.mock import AsyncMock, Mock

import fakeredis.aioredis
import pytest

from app.modules.auth.session.exceptions import InvalidCsrf, InvalidSession
from app.modules.auth.session.infrastructure.repository import RedisSessionRepository
from app.modules.auth.session.module import SessionModuleImpl


def test_csrf_concurrent_bootstrap_expiry_renewal_and_revocation():
    async def scenario():
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        repo = RedisSessionRepository(AsyncMock(return_value=redis), 1)
        tokens = Mock()
        tokens.access_token.return_value = "access"
        session = SessionModuleImpl(repo, tokens)

        async def authenticate(proof):
            return await session.authenticate_refresh(
                None, None, 1, cookie_session_id="session", cookie_token="refresh", csrf=proof
            )

        with pytest.raises(InvalidSession):
            await session.bootstrap_csrf("missing", "refresh")
        await session.store(1, "session", "refresh", True)
        await redis.expire("refresh_session:session", 30)
        proofs = await asyncio.gather(
            *(session.bootstrap_csrf("session", "refresh") for _ in range(8))
        )
        assert len(set(proofs)) == 1
        proof = proofs[0]
        assert proof and len(proof) >= 32
        assert 0 < await redis.ttl("refresh_csrf:session") <= 30
        renewal = await authenticate(proof)
        assert renewal.remember_me
        for invalid in (None, "", "wrong", "한글", "a" * 129):
            with pytest.raises(InvalidCsrf):
                await authenticate(invalid)
        assert await session.refresh(renewal, "one@example.org") == "access"
        assert await authenticate(proof) == renewal
        assert await redis.ttl("refresh_csrf:session") > 30
        await session.revoke_all(1)
        # A stale request finishing after logout cannot resurrect a session.
        with pytest.raises(InvalidSession):
            await session.refresh(renewal, "one@example.org")
        assert await repo.find("session") is None
        assert await repo.csrf("session") is None
        await session.store(1, "session", "new-refresh", False)
        assert await session.bootstrap_csrf("session", "new-refresh") != proof
        await redis.expire("refresh_csrf:session", 0)
        with pytest.raises(InvalidCsrf):
            await authenticate(proof)
        await redis.aclose()

    asyncio.run(scenario())


def test_explicit_refresh_rejects_wrong_owner_or_token_and_malformed_records():
    async def scenario():
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        session = SessionModuleImpl(
            RedisSessionRepository(AsyncMock(return_value=redis), 1), Mock()
        )
        await session.store(1, "sid", "secret", False)
        for owner, token in ((2, "secret"), (1, "wrong"), (1, "한글")):
            with pytest.raises(InvalidSession):
                await session.authenticate_refresh("sid", token, owner, csrf=None)
        for raw in ("bad", "[]", "null", "{}"):
            await redis.set("refresh_session:sid", raw)
            with pytest.raises(InvalidSession):
                await session.authenticate_refresh("sid", "secret", 1, csrf=None)
        await redis.aclose()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("sid", "token", "expected"),
    [
        ("body-id", "body-token", ("body-id", "body-token", False)),
        ("body-id", None, ("body-id", "cookie-token", True)),
        (None, "body-token", ("cookie-id", "body-token", True)),
        ("", "", ("cookie-id", "cookie-token", True)),
    ],
)
def test_refresh_credential_precedence(sid, token, expected):
    from app.modules.auth.session.domain.policy import SessionPolicy

    assert SessionPolicy.refresh_credentials(sid, token, "cookie-id", "cookie-token") == expected
