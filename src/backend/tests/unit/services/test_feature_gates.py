"""Disabled features fail before persistence, token consumption or external I/O."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from app.common.exceptions import DomainError
from app.config.runtime import application_config, billing_config, mail_config, oauth_config
from app.infrastructure.database.provider import transactions
from app.injection import container
from app.main import create_app
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.common.exceptions import BillingDisabled
from app.usecases.account_recovery.request_password_reset import (
    Input as RequestPasswordResetInput,
    RequestPasswordReset,
)
from app.usecases.account_recovery.reset_password import Input as ResetPasswordInput, ResetPassword
from app.usecases.billing_subscription.checkout_status import (
    GetCheckoutStatus,
    Input as GetCheckoutStatusInput,
)
from app.usecases.billing_subscription.subscription import (
    GetSubscription,
    Input as GetSubscriptionInput,
)
from app.usecases.oauth.complete_login import CompleteOAuthLogin, Input as CompleteOAuthLoginInput
from app.usecases.registration.register_user import Input as RegisterUserInput, RegisterUser
from app.usecases.registration.resend_verification_email import (
    Input as ResendVerificationEmailInput,
    ResendVerificationEmail,
)
from app.usecases.registration.verify_email import Input as VerifyEmailInput, VerifyEmail
from app.usecases.session.refresh_token import Input as RefreshTokenInput, RefreshToken

OAUTH_CALLBACK = dict(
    provider="google",
    code="code",
    state="state",
    redirect_uri="https://example.com/callback",
    ip="127.0.0.1",
    agent=None,
    language="en",
)

payments = container().resolve(PaymentProvider)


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

    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    forbidden = AsyncMock(side_effect=AssertionError("Disabled operation reached I/O"))
    monkeypatch.setattr(
        transactions, "scope", Mock(side_effect=AssertionError("Unexpected transaction"))
    )
    from app.infrastructure.redis.provider import redis_manager

    monkeypatch.setattr(redis_manager, "get_client", forbidden)
    operations = {
        "signup": lambda: (
            container()
            .resolve(RegisterUser)
            .execute(
                RegisterUserInput(
                    email="user@example.com", name="Test", password="Password123!", language="en"
                )
            )
        ),
        "refresh": lambda: (
            container()
            .resolve(RefreshToken)
            .execute(
                RefreshTokenInput(
                    session_id=None,
                    refresh_token=None,
                    user_id=None,
                    cookie_session_id=None,
                    cookie_token=None,
                    csrf=None,
                )
            )
        ),
        "verify": lambda: (
            container().resolve(VerifyEmail).execute(VerifyEmailInput(token="token", language="en"))
        ),
        "reset": lambda: (
            container()
            .resolve(ResetPassword)
            .execute(ResetPasswordInput(token="token", password="Password123!"))
        ),
        "forgot": lambda: (
            container()
            .resolve(RequestPasswordReset)
            .execute(RequestPasswordResetInput(email="user@example.com", language="en"))
        ),
        "resend": lambda: (
            container()
            .resolve(ResendVerificationEmail)
            .execute(ResendVerificationEmailInput(email="user@example.com", language="en"))
        ),
        "oauth": lambda: (
            container()
            .resolve(CompleteOAuthLogin)
            .execute(CompleteOAuthLoginInput(**OAUTH_CALLBACK))
        ),
    }
    # When/Then: all entry operations reject before side effects.
    with pytest.raises(DomainError) as error:
        asyncio.run(operations[operation]())
    assert error.value.code == "LOGIN_DISABLED"
    forbidden.assert_not_awaited()


def test_email_disabled_preserves_verification_token(monkeypatch):

    # Given: email is off but ordinary login remains available.
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", False)
    consume = Mock()
    monkeypatch.setattr(transactions, "scope", consume)
    # When/Then: direct verification cannot consume a token or change a user.
    with pytest.raises(DomainError) as error:
        asyncio.run(
            container().resolve(VerifyEmail).execute(VerifyEmailInput(token="token", language="en"))
        )
    assert error.value.code == "EMAIL_DISABLED"
    consume.assert_not_called()


def test_oauth_disabled_preserves_state_and_skips_provider(monkeypatch):
    # Given: OAuth is off independently of password login.
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    monkeypatch.setattr(oauth_config, "OAUTH_ENABLED", False)
    consume = AsyncMock()
    exchange = AsyncMock()
    monkeypatch.setattr(
        "app.modules.auth.oauth.infrastructure.repository.RedisOAuthStateRepository.consume",
        consume,
    )
    monkeypatch.setattr(
        "app.modules.auth.oauth.infrastructure.provider.HttpOAuthProvider.fetch_identity", exchange
    )
    # When/Then: a previously issued callback cannot start a provider exchange.
    with pytest.raises(DomainError) as error:
        asyncio.run(
            container()
            .resolve(CompleteOAuthLogin)
            .execute(CompleteOAuthLoginInput(**OAUTH_CALLBACK))
        )
    assert error.value.code == "OAUTH_PROVIDER_NOT_ENABLED"
    consume.assert_not_awaited()
    exchange.assert_not_awaited()


@pytest.mark.parametrize("operation", ["subscription", "checkout_status"])
def test_billing_disabled_skips_provider(monkeypatch, operation):
    # Given: one switch disables all payment and subscription operations.
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", False)
    provider = Mock(side_effect=AssertionError("Provider must not be constructed"))
    monkeypatch.setattr(payments, "session", provider)
    # When/Then: subscription reads and checkout returns reject without provider I/O.
    with pytest.raises(BillingDisabled) as error:
        asyncio.run(
            container().resolve(GetSubscription).execute(GetSubscriptionInput(1))
            if operation == "subscription"
            else container()
            .resolve(GetCheckoutStatus)
            .execute(GetCheckoutStatusInput(1, "cs_fixture"))
        )
    assert error.value.code == "BILLING_DISABLED"
    provider.assert_not_called()
