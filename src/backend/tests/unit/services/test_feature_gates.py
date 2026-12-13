"""Disabled features fail before persistence, token consumption or external I/O."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from app.common.config.runtime import application_config, billing_config, mail_config, oauth_config
from app.core.error import AuthException
from app.core.error.billing_exception import BillingException
from app.main import create_app
from app.models.oauth import OAuthProvider
from app.models.user import SignupForm
from app.services.auth import AuthService
from app.services.billing import BillingService


@pytest.mark.parametrize("billing", [False, True])
def test_public_config_single_billing_flag(monkeypatch, billing):
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", billing)
    data = TestClient(create_app()).get("/config").json()
    assert data["billing_enabled"] is billing
    assert "subscriptions_enabled" not in data


@pytest.mark.parametrize(
    "operation", ["signup", "refresh", "verify", "reset", "forgot", "resend", "oauth"]
)
def test_login_disabled_blocks_entry_operations(monkeypatch, operation):
    # Given: disabled login and repository/token/provider tripwires.
    import app.services.auth as auth

    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    forbidden = AsyncMock(side_effect=AssertionError("Disabled operation reached I/O"))
    monkeypatch.setattr(auth.transactions, "execute", forbidden)
    from app.common.redis import redis_manager

    monkeypatch.setattr(redis_manager, "get_client", forbidden)
    service = AuthService()
    operations = {
        "signup": lambda: service.signup(
            SignupForm(email="fixture@example.com", name="Fixture", password="Password123!")
        ),
        "refresh": lambda: service.refresh_with_request_context(
            request=Mock(), user_id=1, session_id="sid", refresh_token="token"
        ),
        "verify": lambda: service.verify_email("token"),
        "reset": lambda: service.reset_password("token", "Password123!"),
        "forgot": lambda: service.request_password_reset("fixture@example.com"),
        "resend": lambda: service.resend_verification_email("fixture@example.com"),
        "oauth": lambda: service.oauth_callback_login(
            OAuthProvider.GOOGLE, "code", "state", "https://example.com", Mock(), "sid"
        ),
    }
    # When/Then: all entry operations reject before side effects.
    with pytest.raises(AuthException) as error:
        asyncio.run(operations[operation]())
    assert error.value.code.error == "LOGIN_DISABLED"
    forbidden.assert_not_awaited()


def test_email_disabled_preserves_verification_token(monkeypatch):
    import app.services.auth as auth

    # Given: email is off but ordinary login remains available.
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", False)
    consume = AsyncMock()
    monkeypatch.setattr(auth.transactions, "execute", consume)
    # When/Then: direct verification cannot consume a token or change a user.
    with pytest.raises(AuthException) as error:
        asyncio.run(AuthService().verify_email("token"))
    assert error.value.code.error == "EMAIL_DISABLED"
    consume.assert_not_awaited()


def test_oauth_disabled_preserves_state_and_skips_provider(monkeypatch):
    # Given: OAuth is off independently of password login.
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    monkeypatch.setattr(oauth_config, "OAUTH_ENABLED", False)
    service = AuthService()
    consume = AsyncMock()
    exchange = AsyncMock()
    monkeypatch.setattr(
        "app.modules.oauth.infrastructure.repository.RedisOAuthStateRepository.consume", consume
    )
    monkeypatch.setattr(
        "app.modules.oauth.infrastructure.provider.HttpOAuthProvider.fetch_identity", exchange
    )
    # When/Then: a previously issued callback cannot start a provider exchange.
    with pytest.raises(AuthException) as error:
        asyncio.run(
            service.oauth_callback_login(
                OAuthProvider.GOOGLE, "code", "state", "https://example.com", Mock(), "sid"
            )
        )
    assert error.value.code.error == "OAUTH_PROVIDER_NOT_ENABLED"
    consume.assert_not_awaited()
    exchange.assert_not_awaited()


@pytest.mark.parametrize("operation", ["subscription", "checkout_status"])
def test_billing_disabled_skips_provider(monkeypatch, operation):
    # Given: one switch disables all payment and subscription operations.
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", False)
    service = BillingService()
    provider = Mock(side_effect=AssertionError("Provider must not be constructed"))
    monkeypatch.setattr(service, "_provider", provider)
    # When/Then: subscription reads and checkout returns reject without provider I/O.
    with pytest.raises(BillingException) as error:
        asyncio.run(
            service.subscription(1)
            if operation == "subscription"
            else service.checkout_status(1, "cs_fixture")
        )
    assert error.value.code.error == "BILLING_DISABLED"
    provider.assert_not_called()
