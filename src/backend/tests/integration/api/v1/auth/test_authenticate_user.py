import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest

from app.config.runtime import session_config
from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.auth.identity.infrastructure.schema import AuthIdentity
from app.modules.auth.session.domain.token import TokenProvider
from app.modules.auth.session.infrastructure.token_provider import JwtTokenProvider
from app.modules.user.account.infrastructure.repository import SqlAccountRepository
from app.modules.user.common.infrastructure.schema import User
from app.usecases.request_access.authenticate_user import Input
from tests.fixtures.payload_data import build_signup_payload

tokens = container().resolve(TokenProvider)


pytestmark = pytest.mark.primary_data


def me(client, token):
    return client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_invalid_bearer_stops_before_user_lookup(integration_client, monkeypatch):
    """Expired or malformed tokens keep the bearer error contract and do not query users."""
    lookup = AsyncMock(side_effect=AssertionError("Unexpected account lookup"))
    monkeypatch.setattr(SqlAccountRepository, "find_by_id", lookup)
    expired = JwtTokenProvider(
        session_config.SECRET_KEY, session_config.ALGORITHM, timedelta(minutes=-1)
    )
    for token in ("invalid", expired.access_token("1", "test@example.com")):
        assert token not in repr(Input(token))
        response = me(integration_client, token)
        assert response.status_code == 401
        assert response.json()["detail"]["error"] == "INVALID_TOKEN"
        assert response.json()["detail"]["message"] == "Invalid bearer token."
    lookup.assert_not_awaited()


def test_bearer_uses_current_profile_and_rejects_disabled_user(integration_client, monkeypatch):
    """A signed subject must resolve to a live account on every request."""
    client = integration_client
    created = client.post("/api/v1/auth/signup", json=build_signup_payload()).json()
    token = tokens.access_token(str(created["id"]), "stale@example.com")
    legacy = AsyncMock(side_effect=AssertionError("Unexpected legacy user lookup"))
    from app.modules.user.profile.infrastructure.repository import SqlProfileRepository

    monkeypatch.setattr(SqlProfileRepository, "profile", legacy)

    async def update(*, active):
        async with get_db() as db:
            user = await db.get(User, created["id"])
            user.is_active = active
            if active:
                user.name = "Updated"
                user.bio = "Current profile"
                db.add(AuthIdentity(user_id=user.id, provider="google", identifier="google-id"))
            await db.commit()

    asyncio.run(update(active=True))
    response = me(client, token)
    assert response.status_code == 200
    principal = response.json()
    assert principal["email"] == created["email"]
    assert principal["name"] == "Updated"
    assert principal["bio"] == "Current profile"
    assert principal["has_password"] is True
    assert principal["oauth_providers"] == ["google"]
    asyncio.run(update(active=False))
    for bearer in (token, tokens.access_token("99999", "absent@example.com")):
        response = me(client, bearer)
        assert response.status_code == 404
        assert response.json()["detail"]["error"] == "USER_NOT_FOUND"
    legacy.assert_not_awaited()
