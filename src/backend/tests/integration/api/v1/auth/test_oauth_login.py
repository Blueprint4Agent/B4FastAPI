import asyncio
import json
import re
from io import BytesIO
from unittest.mock import AsyncMock, Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.config.runtime import oauth_config, redis_config
from app.http.responses.cookies import refresh_cookie_names
from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.auth.identity.infrastructure.schema import AuthIdentity
from app.modules.auth.session.infrastructure.repository import RedisSessionRepository
from app.modules.notification.inbox.infrastructure.schema import InboxRow as InboxNotification
from app.modules.notification.inbox.module import InboxModuleImpl
from app.modules.notification.mail.domain.mail import MailQueue
from app.modules.user.common.infrastructure.schema import User
from tests.fixtures.payload_data import build_signup_payload

pytestmark = pytest.mark.primary_data


@pytest.fixture(autouse=True)
def oauth(monkeypatch):
    monkeypatch.setattr(redis_config, "REDIS_IN_MEMORY", True)
    monkeypatch.setattr(oauth_config, "OAUTH_ENABLED", True)
    monkeypatch.setattr(oauth_config, "OAUTH_ALLOWED_PROVIDERS", "google,github")
    for provider in ("GOOGLE", "GITHUB"):
        monkeypatch.setattr(oauth_config, f"OAUTH_{provider}_CLIENT_ID", "client")
        monkeypatch.setattr(oauth_config, f"OAUTH_{provider}_CLIENT_SECRET", "secret")
    http, welcome = Mock(), AsyncMock()
    monkeypatch.setattr("app.modules.auth.oauth.infrastructure.provider.urlopen", http)
    monkeypatch.setattr(container().resolve(MailQueue), "enqueue_welcome", welcome)
    return http, welcome


def response(payload):
    return BytesIO(json.dumps(payload).encode())


def start(client, provider="google"):
    result = client.get(f"/api/v1/auth/oauth/{provider}/start", follow_redirects=False)
    assert result.status_code == 307
    params = parse_qs(urlsplit(result.headers["location"]).query)
    assert params["client_id"] == ["client"]
    assert params["redirect_uri"][0].endswith(f"/oauth/{provider}/callback")
    assert params["scope"] == [
        "openid email profile" if provider == "google" else "read:user user:email"
    ]
    assert "client_secret" not in params
    return params["state"][0]


def callback(client, state, provider="google"):
    result = client.get(
        f"/api/v1/auth/oauth/{provider}/callback",
        params={"state": state, "code": "code"},
        headers={"Accept-Language": "ko-KR", "User-Agent": "oauth-test"},
        follow_redirects=False,
    )
    assert result.status_code == 307
    return result


def failed(result, error):
    assert parse_qs(urlsplit(result.headers["location"]).query)["error"] == [error]
    assert "set-cookie" not in result.headers


async def counts():
    async with get_db() as db:
        return [
            await db.scalar(select(func.count()).select_from(model))
            for model in (User, AuthIdentity, InboxNotification)
        ]


def google(**changes):
    profile = dict(sub="id-1", email="tester@example.com", name="Tester", email_verified=True)
    profile.update(changes)
    return [response({"access_token": "token"}), response(profile)]


def test_new_oauth_account_uses_stable_fallback_for_invalid_name(integration_client, oauth):
    """Scenario: a provider name never replaces an existing nickname."""
    http, welcome = oauth

    async def stored_name():
        async with get_db() as db:
            return await db.scalar(select(User.name).where(User.email == "tester@example.com"))

    # Given: a provider name containing an emoji, then a different valid name.
    http.side_effect = google(name="Tester🔥") + google(name="Updated")
    # When: the new account is created.
    callback(integration_client, start(integration_client))
    nickname = asyncio.run(stored_name())
    assert re.fullmatch(r"User-[0-9a-f]{8}", nickname)
    welcome.assert_awaited_once_with(
        to_email="tester@example.com", user_name=nickname, language="ko"
    )
    # Then: a later successful login keeps the same saved nickname.
    result = callback(integration_client, start(integration_client))
    assert all(key in result.cookies for key in refresh_cookie_names())
    assert asyncio.run(stored_name()) == nickname


def test_oauth_greeting_is_only_queued_for_new_identity(integration_client, oauth):
    """First login creates an account. A linked identifier wins even after an email change."""
    http, welcome = oauth
    client = integration_client
    http.side_effect = google() + google(email="other@example.com")
    for _ in range(2):
        state = start(client)
        result = callback(client, state)
        assert urlsplit(result.headers["location"]).path.endswith(
            oauth_config.OAUTH_FRONTEND_SUCCESS_PATH
        )
        assert all(key in result.cookies for key in refresh_cookie_names())
        assert all("Max-Age=" in cookie for cookie in result.headers.get_list("set-cookie"))
        failed(callback(client, state), "INVALID_TOKEN")
    assert http.call_count == 4
    token_request = http.call_args_list[0].args[0]
    assert parse_qs(token_request.data.decode())["grant_type"] == ["authorization_code"]
    assert http.call_args_list[1].args[0].get_header("Authorization") == "Bearer token"
    assert asyncio.run(counts()) == [1, 1, 1]
    welcome.assert_awaited_once_with(
        to_email="tester@example.com", user_name="Tester", language="ko"
    )


def test_github_links_verified_primary_email(integration_client, oauth):
    """Link the verified primary email without replacing the existing password or welcoming twice."""
    http, welcome = oauth
    client = integration_client
    user = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()
    welcome.reset_mock()
    http.side_effect = [
        response({"access_token": "token"}),
        response({"id": 42, "email": None, "login": "tester"}),
        response(
            [
                {"email": "other@example.com", "verified": True},
                {"email": "Tester@example.com", "primary": True, "verified": True},
            ]
        ),
    ]
    result = callback(client, start(client, "github"), "github")
    assert all(key in result.cookies for key in refresh_cookie_names())
    assert http.call_args.args[0].full_url.endswith("/emails")
    assert asyncio.run(counts()) == [1, 2, 1]

    async def inspect():
        async with get_db() as db:
            row = await db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "github"))
            assert row.user_id == user["id"] and row.identifier == "42"
            assert row.last_login_at and row.last_login_user_agent == "oauth-test"

    asyncio.run(inspect())
    welcome.assert_not_awaited()


def test_state_mismatch_consumes_proof_before_http(integration_client, oauth):
    http, welcome = oauth
    state = start(integration_client)
    failed(callback(integration_client, state, "github"), "INVALID_TOKEN")
    failed(callback(integration_client, state), "INVALID_TOKEN")
    http.assert_not_called()
    welcome.assert_not_awaited()


@pytest.mark.parametrize("case", ["unverified", "missing", "exchange", "provider"])
def test_invalid_provider_response_prevents_login(integration_client, oauth, case):
    http, welcome = oauth
    http.side_effect = {
        "unverified": google(email_verified="false"),
        "missing": google(sub=None),
        "exchange": [response({})],
        "provider": [TimeoutError()],
    }[case]
    result = callback(integration_client, start(integration_client))
    failed(result, "OAUTH_PROVIDER_REQUEST_FAILED" if case == "provider" else "INVALID_TOKEN")
    assert asyncio.run(counts()) == [0, 0, 0]
    welcome.assert_not_awaited()


def test_oauth_duplicate_provider_rejects_link(integration_client, oauth):
    http, welcome = oauth
    http.side_effect = google() + google(sub="id-2")
    client = integration_client
    assert "set-cookie" in callback(client, start(client)).headers
    failed(callback(client, start(client)), "OAUTH_IDENTITY_CONFLICT")
    assert asyncio.run(counts()) == [1, 1, 1]
    welcome.assert_awaited_once()


def test_oauth_signup_failure_rolls_back_all_writes(integration_client, oauth, monkeypatch):
    http, welcome = oauth
    http.side_effect = google()
    store = AsyncMock()
    monkeypatch.setattr(RedisSessionRepository, "store", store)
    monkeypatch.setattr(
        InboxModuleImpl,
        "welcome",
        AsyncMock(side_effect=IntegrityError("inbox", {}, ValueError())),
    )
    state = start(integration_client)
    failed(callback(integration_client, state), "OAUTH_SIGNUP_FAILED")
    failed(callback(integration_client, state), "INVALID_TOKEN")
    assert asyncio.run(counts()) == [0, 0, 0]
    store.assert_not_awaited()
    welcome.assert_not_awaited()


def test_inactive_identity_cannot_fall_back_to_another_account(integration_client, oauth):
    """A disabled provider owner must not sign in through a new matching email."""
    http, welcome = oauth
    client = integration_client
    http.side_effect = google() + google(email="second@example.com")
    assert "set-cookie" in callback(client, start(client)).headers
    client.post("/api/v1/auth/signup", json=build_signup_payload(email="second@example.com"))

    async def disable():
        async with get_db() as db:
            owner = await db.scalar(select(User).where(User.email == "tester@example.com"))
            owner.is_active = False
            await db.commit()

    asyncio.run(disable())
    welcome.reset_mock()
    failed(callback(client, start(client)), "INVALID_CREDENTIALS")
    assert asyncio.run(counts()) == [2, 2, 2]
    welcome.assert_not_awaited()
