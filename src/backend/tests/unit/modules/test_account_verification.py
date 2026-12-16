import asyncio
import hashlib
import hmac
import json
from unittest.mock import AsyncMock

import fakeredis.aioredis
import pytest

from app.modules.auth.verification.exceptions import (
    DeletionCodeThrottled,
    InvalidDeletionCode,
    InvalidPasswordCode,
    PasswordCodeThrottled,
)
from app.modules.auth.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.auth.verification.module import VerificationModuleImpl


@pytest.mark.parametrize("purpose", ["account_delete", "password_change"])
def test_codes_are_user_bound_expiring_single_use_and_attempt_limited(purpose):
    """Scenario: email possession is checked atomically and cannot be bypassed by replay or resend."""

    async def scenario():
        # Given: isolated Redis and a user-bound challenge.
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        repository = RedisVerificationRepository(
            AsyncMock(return_value=redis), 10, 5, secret="fixture"
        )

        def issue(user):
            return repository.issue_code(user, purpose)

        def consume(user, code):
            return repository.verify_code(user, code, purpose, consume=True)

        code, _ = await issue(1)
        assert len(code) == 6 and code.isascii() and code.isdigit()
        assert code not in await redis.get(f"{purpose}:1:challenge")
        assert not await consume(2, code)
        # When: two requests race with the same correct code.
        outcomes = await asyncio.gather(consume(1, code), consume(1, code))
        # Then: only one may proceed to deletion; cooldown and attempts survive resends.
        assert outcomes.count(True) == 1
        assert (await issue(1))[0] is None
        for user_id in (3, 4):
            candidate, _ = await issue(user_id)
            if user_id == 3:
                await redis.delete(f"{purpose}:{user_id}:challenge")
                assert not await consume(user_id, candidate)
            else:
                wrong = "000000" if candidate != "000000" else "111111"
                for _ in range(5):
                    assert not await consume(user_id, wrong)
                assert not await consume(user_id, candidate)
                await redis.delete(f"{purpose}:4:cooldown")
                new_code, wait = await issue(4)
                assert new_code is None and wait > 60
        await redis.aclose()

    asyncio.run(scenario())


@pytest.mark.parametrize("purpose", ["account_delete", "password_change"])
def test_resends_invalidate_previous_code_and_request_budget_is_bounded(monkeypatch, purpose):
    """Scenario: only the latest code works and repeated requests cannot flood a mailbox."""

    async def scenario():
        # Given: deterministic distinct codes and isolated storage.
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        repository = RedisVerificationRepository(
            AsyncMock(return_value=redis), 10, 5, secret="fixture"
        )
        values = iter(range(123450, 123460))
        monkeypatch.setattr(
            "app.modules.auth.verification.infrastructure.repository.secrets.randbelow",
            lambda _: next(values),
        )
        first = None
        for _ in range(5):
            await redis.delete(f"{purpose}:1:cooldown")
            code, _ = await repository.issue_code(1, purpose)
            first = first or code
        # When: a sixth request arrives after the per-send cooldown.
        await redis.delete(f"{purpose}:1:cooldown")
        blocked, wait = await repository.issue_code(1, purpose)
        # Then: the hourly budget rejects it; the original code is invalid.
        assert blocked is None and wait > 60
        assert not await repository.verify_code(1, first, purpose, consume=True)
        assert await repository.verify_code(1, code, purpose, consume=True)
        await redis.aclose()

    asyncio.run(scenario())


@pytest.mark.parametrize("purpose", ["account_delete", "password_change"])
def test_check_preserves_expiry_and_consumption_and_resend_resets_ttl(monkeypatch, purpose):
    """Scenario: checking does not extend a code; resending replaces it for ten minutes."""

    async def scenario():
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        repository = RedisVerificationRepository(
            AsyncMock(return_value=redis), 10, 5, secret="fixture"
        )
        values = iter([123450, 123451])
        monkeypatch.setattr(
            "app.modules.auth.verification.infrastructure.repository.secrets.randbelow",
            lambda _: next(values),
        )
        first, wait = await repository.issue_code(1, purpose)
        assert wait == 30
        key = f"{purpose}:1:challenge"
        await redis.expire(key, 120)
        assert await repository.verify_code(1, first, purpose, consume=False)
        assert 0 < await redis.ttl(key) <= 120
        await redis.delete(f"{purpose}:1:cooldown")
        second, _ = await repository.issue_code(1, purpose)
        assert 590 <= await redis.ttl(key) <= 600
        assert not await repository.verify_code(1, first, purpose, consume=False)
        assert await repository.verify_code(1, second, purpose, consume=False)
        assert await repository.verify_code(1, second, purpose, consume=True)
        assert not await repository.verify_code(1, second, purpose, consume=True)
        await redis.aclose()

    asyncio.run(scenario())


@pytest.mark.parametrize("purpose", ["password_change", "account_delete"])
def test_preexisting_challenges_are_compatible_and_purpose_bound(purpose):
    async def scenario():
        redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        repo = RedisVerificationRepository(AsyncMock(return_value=redis), 10, 5, secret="fixture")
        module = VerificationModuleImpl(repo)
        # Given: a challenge issued before the module migration.
        code = "012345"
        digest = hmac.new(
            b"fixture", f"{purpose.replace('_', '-')}:{17}:nonce:{code}".encode(), hashlib.sha256
        ).hexdigest()
        await redis.setex(
            f"{purpose}:17:challenge", 60, json.dumps({"nonce": "nonce", "digest": digest})
        )
        if purpose == "password_change":
            check, consume, other = (
                module.check_password_code,
                module.consume_password_code,
                module.check_deletion_code,
            )
            invalid, wrong_purpose = InvalidPasswordCode, InvalidDeletionCode
            issue, throttled = module.issue_password_code, PasswordCodeThrottled
        else:
            check, consume, other = (
                module.check_deletion_code,
                module.consume_deletion_code,
                module.check_password_code,
            )
            invalid, wrong_purpose = InvalidDeletionCode, InvalidPasswordCode
            issue, throttled = module.issue_deletion_code, DeletionCodeThrottled
        # When: a preview succeeds, only the matching purpose can consume it once.
        with pytest.raises(wrong_purpose):
            await other(17, code)
        await check(17, code)
        await consume(17, code)
        with pytest.raises(invalid):
            await consume(17, code)
        # Then: a second request inside the cooldown returns the correct domain error.
        await issue(18)
        with pytest.raises(throttled) as error:
            await issue(18)
        assert 0 < error.value.details["remaining_seconds"] <= 30
        await redis.aclose()

    asyncio.run(scenario())
