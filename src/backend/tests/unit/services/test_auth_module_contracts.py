import asyncio
from threading import get_ident
from unittest.mock import AsyncMock

import pytest

from app.modules.credential.domain.entity import Credential
from app.modules.credential.infrastructure import password_hasher
from app.modules.credential.module import CredentialModuleImpl
from app.modules.credential.repository import CredentialRepository
from app.modules.login_attempt.domain.policy import LoginAttemptPolicy


@pytest.mark.parametrize(("failures", "remaining"), [(0, 3), (2, 1), (3, 0), (4, 0)])
def test_login_attempt_budget_stops_at_zero(failures, remaining):
    assert LoginAttemptPolicy(limit=3).remaining(failures) == remaining


def test_password_work_runs_outside_event_loop(monkeypatch):
    """Scenario: both blocking operations run on worker threads."""
    main_thread = get_ident()
    calls = []

    def hash_password(password):
        calls.append(("hash", get_ident()))
        return "digest"

    def verify_password(password, digest):
        calls.append(("verify", get_ident()))
        return digest == "digest"

    monkeypatch.setattr(password_hasher, "hash_password", hash_password)
    monkeypatch.setattr(password_hasher, "verify_password", verify_password)

    async def exercise():
        adapter = password_hasher.StoredPasswordHasher()
        digest = await adapter.hash("example")
        assert await adapter.verify("example", digest)

    asyncio.run(exercise())
    assert [name for name, _ in calls] == ["hash", "verify"]
    assert all(thread != main_thread for _, thread in calls)


def test_password_change_defers_hashing_and_keeps_original_digest():
    """Scenario: preparation captures a snapshot and defers expensive work until execution."""
    repository = AsyncMock(spec=CredentialRepository)
    original = Credential(7, "original")
    repository.find.return_value = original
    hasher = AsyncMock()
    hasher.hash.return_value = "replacement"
    module = CredentialModuleImpl(repository, hasher)

    async def exercise():
        change = await module.prepare_change(7, "NewPassword1!")
        hasher.hash.assert_not_awaited()
        repository.replace.assert_not_awaited()
        await change()

    asyncio.run(exercise())
    repository.find.assert_awaited_once_with(7)
    hasher.hash.assert_awaited_once_with("NewPassword1!")
    repository.replace.assert_awaited_once_with(original, "replacement")
