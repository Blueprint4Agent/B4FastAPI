import asyncio
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.bootstrap.dependencies import get_db
from app.core.config.settings import SETTINGS
from app.models.user import User, Users
from app.modules.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.session.infrastructure.repository import RedisSessionRepository
from tests.fixtures.payload_data import build_login_payload, build_signup_payload

pytestmark = pytest.mark.primary_data


@pytest.fixture(autouse=True)
def isolated_cache(monkeypatch):
    """Reset IP and per-user challenge counters with each isolated test database."""
    monkeypatch.setattr(SETTINGS, "REDIS_IN_MEMORY", True)


@pytest.mark.email_enabled
def test_signup_rolls_back_before_mail(email_enabled_integration_client, monkeypatch):
    """Scenario: failure of the last signup write leaves no account or mail."""
    client = email_enabled_integration_client
    payload = build_signup_payload()

    async def fail(self, user_id, title, body):
        await self._db.flush()
        raise IntegrityError("inbox", {}, ValueError("unavailable"))

    async def lookup():
        async with get_db() as db:
            return await db.scalar(select(User.id).where(User.email == payload["email"]))

    # Given / When: earlier module inserts have reached the DB when inbox fails.
    with monkeypatch.context() as patch:
        patch.setattr(SqlInboxRepository, "add_welcome", fail)
        response = client.post("/api/v1/auth/signup", json=payload)
    # Then: no partial commit, no post-commit work, and the same signup can retry.
    assert response.json()["detail"]["error"] == "SIGNUP_FAILED"
    assert asyncio.run(lookup()) is None
    assert not client.published_mail
    assert client.post("/api/v1/auth/signup", json=payload).status_code == 200
    assert len(client.published_mail) == 1


def test_login_transports_share_attempts(integration_client, monkeypatch):
    """Scenario: missing identity and bad password share the login attempt budget."""
    client = integration_client
    monkeypatch.setattr(SETTINGS, "LOGIN_FAILED_LIMIT", 2)
    assert client.post("/api/v1/auth/signup", json=build_signup_payload()).status_code == 200
    first = client.post("/api/v1/auth/login", json=build_login_payload(email="absent@example.com"))
    assert first.status_code == 401
    assert first.json()["detail"]["details"]["remaining_attempts"] == 1
    second = client.post(
        "/api/v1/auth/token", data={"username": "tester@example.com", "password": "BadPassword1!"}
    )
    assert second.status_code == 423
    assert client.post("/api/v1/auth/login", json=build_login_payload()).status_code == 423


def test_revoke_failure_prevents_password_write(integration_client, monkeypatch):
    """Scenario: renewal must be invalidated before updating a credential."""
    client = integration_client
    user_id = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()["id"]
    login = client.post("/api/v1/auth/login", json=build_login_payload()).json()
    headers = {"Authorization": "Bearer " + login["access_token"]}
    before = asyncio.run(Users.get_auth_user_by_id(user_id)).password_hash
    monkeypatch.setattr(SETTINGS, "EMAIL_ENABLED", True)
    sender = AsyncMock()
    monkeypatch.setattr("app.core.mail.queue.MAIL_QUEUE_SERVICE.enqueue_password_change", sender)
    assert client.post("/api/v1/auth/me/password/code", headers=headers).status_code == 200
    monkeypatch.setattr(
        RedisSessionRepository, "revoke_all", AsyncMock(side_effect=OSError("offline"))
    )
    result = client.post(
        "/api/v1/auth/me/password",
        headers=headers,
        json={"code": sender.call_args.kwargs["code"], "password": "AnotherPass1!"},
    )
    assert result.status_code == 503
    assert result.json()["detail"]["error"] == "PASSWORD_CHANGE_FAILED"
    assert asyncio.run(Users.get_auth_user_by_id(user_id)).password_hash == before
