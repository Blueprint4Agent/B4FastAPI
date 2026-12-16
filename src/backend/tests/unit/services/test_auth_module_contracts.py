import asyncio
from threading import get_ident
from unittest.mock import AsyncMock

import bcrypt
import pytest

from app.modules.auth.credential.domain.entity import Credential
from app.modules.auth.credential.infrastructure import password_hasher
from app.modules.auth.credential.module import CredentialModuleImpl
from app.modules.auth.credential.repository import CredentialRepository
from app.modules.auth.login_attempt.domain.policy import LoginAttemptPolicy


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

    monkeypatch.setattr(password_hasher.StoredPasswordHasher._context, "hash", hash_password)
    monkeypatch.setattr(password_hasher.StoredPasswordHasher._context, "verify", verify_password)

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


def test_stored_password_formats_and_malformed_digests():
    """Scenario: new credentials use Argon2 and existing bcrypt credentials still work."""

    async def exercise():
        adapter = password_hasher.StoredPasswordHasher()
        password = "FixturePass1!"
        fresh = await adapter.hash(password)
        assert fresh.startswith("$argon2")
        legacy = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=4)).decode()
        for digest in (
            fresh,
            legacy,
            legacy.replace("$2b$", "$2a$"),
            legacy.replace("$2b$", "$2y$"),
        ):
            assert await adapter.verify(password, digest)
            assert not await adapter.verify("WrongPass1!", digest)
        for invalid in ("", "unrecognized", "$argon2id$broken", "$2b$broken"):
            assert not await adapter.verify(password, invalid)

    asyncio.run(exercise())
