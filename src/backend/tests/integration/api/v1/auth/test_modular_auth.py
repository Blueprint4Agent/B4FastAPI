import asyncio
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config.runtime import attempts_config, mail_config, redis_config
from app.infrastructure.database.provider import get_db, transactions
from app.injection import container
from app.modules.auth.session.infrastructure.repository import RedisSessionRepository
from app.modules.notification.inbox.module import InboxModuleImpl
from app.modules.notification.mail.domain.mail import MailQueue
from app.modules.user.common.infrastructure.schema import User
from tests.fixtures.credentials import stored_digest
from tests.fixtures.payload_data import build_login_payload, build_signup_payload

pytestmark = pytest.mark.primary_data


@pytest.fixture(autouse=True)
def isolated_cache(monkeypatch):
    """Reset IP and per-user challenge counters with each isolated test database."""
    monkeypatch.setattr(redis_config, "REDIS_IN_MEMORY", True)


@pytest.mark.email_enabled
def test_signup_rolls_back_before_mail(email_enabled_integration_client, monkeypatch):
    """Scenario: failure of the last signup write leaves no account or mail."""
    client = email_enabled_integration_client
    payload = build_signup_payload()

    async def fail(self, user_id):
        await transactions.current_session().flush()
        raise IntegrityError("inbox", {}, ValueError("unavailable"))

    async def lookup():
        async with get_db() as db:
            return await db.scalar(select(User.id).where(User.email == payload["email"]))

    # Given / When: earlier module inserts have reached the DB when inbox fails.
    with monkeypatch.context() as patch:
        patch.setattr(InboxModuleImpl, "welcome", fail)
        response = client.post("/api/v1/auth/signup", json=payload)
    # Then: no partial commit, no post-commit work, and the same signup can retry.
    assert response.json()["detail"]["error"] == "SIGNUP_FAILED"
    assert asyncio.run(lookup()) is None
    assert not client.published_mail
    assert client.post("/api/v1/auth/signup", json=payload).status_code == 200
    assert len(client.published_mail) == 1


def test_login_transports_reject_weak_passwords(integration_client):
    """Scenario: both login forms enforce the same credential policy as signup."""
    # Given: a registered account and a password within the length limit.
    client = integration_client
    signup = build_signup_payload()
    assert client.post("/api/v1/auth/signup", json=signup).status_code == 200
    weak = "lowercase1!"
    # When: both login transports receive a password without an uppercase letter.
    responses = [
        client.post(
            "/api/v1/auth/login", json=build_login_payload(email=signup["email"], password=weak)
        ),
        client.post("/api/v1/auth/token", data={"username": signup["email"], "password": weak}),
    ]
    # Then: both return field errors without leaking the password.
    for response in responses:
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["body", "password"]
        assert weak not in response.text


def test_login_transports_share_attempts(integration_client, monkeypatch):
    """Scenario: missing identity and bad password share the login attempt budget."""
    client = integration_client
    monkeypatch.setattr(attempts_config, "LOGIN_FAILED_LIMIT", 2)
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
    before = asyncio.run(stored_digest(user_id))
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    sender = AsyncMock()
    monkeypatch.setattr(container().resolve(MailQueue), "enqueue_password_change", sender)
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
    assert asyncio.run(stored_digest(user_id)) == before


def _last_link_token(client, kind: str) -> str:
    message = client.published_mail[-1][1]["message"]
    assert message["kind"] == kind
    return parse_qs(urlsplit(message["link"]).query)["token"][0]


@pytest.mark.email_enabled
def test_resend_preserves_privacy_and_replaces_link(email_enabled_integration_client):
    """Scenario: only an active, pending email identity receives a fresh link."""
    client = email_enabled_integration_client
    endpoint = "/api/v1/auth/resend-verification"
    email = {"email": "tester@example.com"}
    # Given: no account exists for the address.
    unknown = client.post(endpoint, json=email)
    assert unknown.status_code == 200
    assert not client.published_mail
    assert client.post("/api/v1/auth/signup", json=build_signup_payload()).status_code == 200
    first = _last_link_token(client, "signup_verification")
    # When: the pending account requests another link.
    resent = client.post(endpoint, json=email, headers={"X-App-Language": "ko"})
    second = _last_link_token(client, "signup_verification")
    message = client.published_mail[-1][1]["message"]
    assert message["to_email"] == email["email"]
    assert message["user_name"] == "Tester"
    assert message["language"] == "ko"
    assert resent.status_code == 200 and resent.json() == unknown.json()
    assert first != second
    # Then: the old link fails, and verified accounts get the same response without mail.
    assert client.post("/api/v1/auth/verify-email", json={"token": first}).status_code == 401
    verified = client.post("/api/v1/auth/verify-email", json={"token": second})
    assert verified.status_code == 200
    assert verified.json()["user"]["is_verified"] is True
    assert client.post(endpoint, json=email).json() == unknown.json()
    assert len(client.published_mail) == 3


@pytest.mark.email_enabled
def test_recovery_invalidates_session_and_rejects_replay(email_enabled_integration_client):
    """Scenario: use a real reset link after login and verify session invalidation."""
    client = email_enabled_integration_client
    email = {"email": "tester@example.com"}
    # Given: an active user with a valid refresh session.
    unknown = client.post("/api/v1/auth/forgot-password", json=email)
    assert unknown.status_code == 200 and not client.published_mail
    client.post("/api/v1/auth/signup", json=build_signup_payload())
    token = _last_link_token(client, "signup_verification")
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    login = client.post("/api/v1/auth/login", json=build_login_payload())
    assert login.status_code == 200
    session = {
        "session_id": client.cookies["template_refresh_sid"],
        "refresh_token": login.json()["refresh_token"],
    }
    # When: password recovery succeeds once.
    requested = client.post("/api/v1/auth/forgot-password", json=email)
    assert requested.status_code == 200 and requested.json() == unknown.json()
    message = client.published_mail[-1][1]["message"]
    assert message["to_email"] == email["email"]
    assert message["user_name"] == "Tester"
    reset = {"token": _last_link_token(client, "password_reset"), "password": "Replacement1!"}
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 200
    # Then: the original session, link and password no longer work.
    assert client.post("/api/v1/auth/refresh", json=session).status_code == 401
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 401
    assert client.post("/api/v1/auth/login", json=build_login_payload()).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login", json=build_login_payload(password=reset["password"])
        ).status_code
        == 200
    )


@pytest.mark.email_enabled
def test_inactive_user_cannot_consume_links_or_request_more(email_enabled_integration_client):
    """Scenario: the account is disabled while activation and reset links are outstanding."""
    client = email_enabled_integration_client
    email = {"email": "tester@example.com"}
    user_id = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()["id"]
    verification = _last_link_token(client, "signup_verification")
    client.post("/api/v1/auth/forgot-password", json=email)
    reset = _last_link_token(client, "password_reset")

    async def disable():
        async with get_db() as db, db.begin():
            row = await db.get(User, user_id)
            row.is_active = False

    asyncio.run(disable())
    for endpoint in ("resend-verification", "forgot-password"):
        assert client.post(f"/api/v1/auth/{endpoint}", json=email).status_code == 200
    assert len(client.published_mail) == 2
    verify_response = client.post("/api/v1/auth/verify-email", json={"token": verification})
    reset_response = client.post(
        "/api/v1/auth/reset-password", json={"token": reset, "password": "Replacement1!"}
    )
    for response in (verify_response, reset_response):
        assert response.json()["detail"]["error"] == "USER_NOT_FOUND"


@pytest.mark.email_enabled
def test_welcome_failure_preserves_activation(
    email_enabled_integration_client, monkeypatch, caplog
):
    """Scenario: a failed greeting cannot roll back an activated account."""
    client = email_enabled_integration_client
    client.post("/api/v1/auth/signup", json=build_signup_payload())
    token = _last_link_token(client, "signup_verification")
    failed = AsyncMock(side_effect=OSError("offline"))
    monkeypatch.setattr(container().resolve(MailQueue), "enqueue_welcome", failed)
    result = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert result.status_code == 200
    failed.assert_awaited_once()
    assert caplog.text.count("WELCOME_EMAIL_QUEUE_FAILED") == 1
    assert client.post("/api/v1/auth/login", json=build_login_payload()).status_code == 200


def test_deletion_rollback_keeps_account_and_discards_notice(integration_client, monkeypatch):
    """Scenario: failed deletion cannot leave a pending notice or start post-commit cleanup."""
    from app.modules.notification.outbox.infrastructure.schema import (
        NotificationRow as Notification,
    )
    from app.modules.user.account.infrastructure.repository import SqlAccountRepository
    from app.modules.user.profile_photo.module import ProfilePhotoModuleImpl
    from tests.fixtures.account import request_delete_code

    client = integration_client
    signup = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()
    login = client.post("/api/v1/auth/login", json=build_login_payload()).json()
    headers = {"Authorization": "Bearer " + login["access_token"]}
    code = request_delete_code(client, headers, monkeypatch)
    payload = {"email": signup["email"], "code": code}
    cleanup = AsyncMock()
    revoke = AsyncMock()
    monkeypatch.setattr(ProfilePhotoModuleImpl, "cleanup", cleanup)
    monkeypatch.setattr(RedisSessionRepository, "revoke_all", revoke)

    async def notice():
        async with get_db() as db:
            return await db.scalar(
                select(Notification.id).where(Notification.kind == "account_deleted")
            )

    staged = []
    original = SqlAccountRepository.delete

    async def fail(self, user_id):
        await original(self, user_id)
        await self._db.flush()
        staged.append(await self._db.scalar(select(Notification.id)))
        raise RuntimeError("write failed")

    # Given a valid code, fail after both writes reach the same database transaction.
    with monkeypatch.context() as patch:
        patch.setattr(SqlAccountRepository, "delete", fail)
        response = client.request("DELETE", "/api/v1/auth/me", headers=headers, json=payload)
    # Then both writes roll back, while the external proof remains consumed.
    assert response.json()["detail"]["error"] == "ACCOUNT_DELETE_FAILED"
    assert len(staged) == 1 and staged[0]
    assert asyncio.run(notice()) is None
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    replay = client.request("DELETE", "/api/v1/auth/me", headers=headers, json=payload)
    assert replay.json()["detail"]["error"] == "ACCOUNT_DELETE_CODE_INVALID"
    cleanup.assert_not_awaited()
    revoke.assert_not_awaited()
