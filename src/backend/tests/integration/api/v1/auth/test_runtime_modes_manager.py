import asyncio

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.cli.manage_user_role import change_role
from app.config.application import ApplicationConfig
from app.config.runtime import application_config, session_config
from app.infrastructure.database.provider import get_db
from app.injection import container
from app.modules.auth.identity.infrastructure.schema import AuthIdentity
from app.modules.auth.session.domain.token import TokenProvider
from app.modules.user.common.infrastructure.schema import User
from app.modules.user.directory.infrastructure.schema import RoleChangeAudit
from app.routers.common.responses import UserResponse
from app.routers.common.types import UserRole
from app.usecases.startup.bootstrap import initialize
from app.usecases.startup.client_profile import client_config
from tests.fixtures.credentials import stored_digest
from tests.fixtures.payload_data import build_login_payload, build_signup_payload

tokens = container().resolve(TokenProvider)


def test_production_requires_login_and_known_mode():
    """Configuration cannot enable login-free production or accept a misspelled mode."""
    with pytest.raises(ValueError, match="requires LOGIN_ENABLED"):
        ApplicationConfig(APP_MODE="production", LOGIN_ENABLED=False)
    with pytest.raises(ValidationError):
        ApplicationConfig(APP_MODE="prod")
    assert (
        ApplicationConfig(
            APP_MODE="production",
            LOGIN_ENABLED=True,
        ).APP_MODE
        == "production"
    )


@pytest.mark.primary_data
def test_bootstrap_never_promotes_existing_account(integration_client, monkeypatch):
    """A matching normal email must not become a password-free administrator."""
    email = "existing@example.com"
    integration_client.post("/api/v1/auth/signup", json=build_signup_payload(email=email))
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(application_config, "BOOTSTRAP_USER_EMAIL", email)
    with pytest.raises(ValueError, match="identity conflict"):
        UserResponse.model_validate(asyncio.run(initialize()))

    async def current():
        async with get_db() as db:
            return await db.scalar(select(User).where(User.email == email))

    user = asyncio.run(current())
    assert user.role == UserRole.USER


@pytest.mark.primary_data
def test_bootstrap_is_dedicated_and_blocked_in_production(integration_client, monkeypatch):
    """Mode transition rejects old bootstrap sessions and application API keys."""
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(application_config, "BOOTSTRAP_USER_EMAIL", "dev-only@example.com")
    user = UserResponse.model_validate(asyncio.run(initialize()))
    assert UserResponse.model_validate(asyncio.run(initialize())).id == user.id

    async def identity_owner():
        async with get_db() as db:
            return await db.scalar(
                select(AuthIdentity.user_id).where(
                    AuthIdentity.provider == "bootstrap", AuthIdentity.identifier == user.email
                )
            )

    assert asyncio.run(identity_owner()) == user.id
    assert asyncio.run(stored_digest(user.id)) is None
    config = asyncio.run(client_config(user.id))
    assert config["bootstrap_user"]["oauth_providers"] == ("bootstrap",)
    assert not config["bootstrap_user"]["has_password"]
    token = tokens.access_token(subject=str(user.id), email=user.email)
    headers = {"Authorization": f"Bearer {token}"}
    assert integration_client.get("/api/v1/auth/me", headers=headers).status_code == 200
    issued = integration_client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "mode-test"}
    )
    assert issued.status_code == 200
    key_headers = {"X-API-Key": issued.json()["api_key"]}
    assert integration_client.get("/api/v1/auth/me", headers=key_headers).status_code == 200
    # Production public config cannot expose a development identity/token.
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    monkeypatch.setattr(application_config, "APP_MODE", "production")
    for credentials in (headers, key_headers, {**headers, **key_headers}):
        denied = integration_client.get("/api/v1/auth/me", headers=credentials)
        assert denied.status_code == 403
        assert denied.json()["detail"]["error"] == "INSUFFICIENT_ROLE"
    config = integration_client.get("/config").json()
    assert config["app_mode"] == "production"
    assert config["bootstrap_user"] is None
    assert config["bootstrap_access_token"] is None
    with pytest.raises(ValueError, match="requires development"):
        UserResponse.model_validate(asyncio.run(initialize()))


@pytest.mark.primary_data
def test_manager_directory_audit_and_last_admin(integration_client):
    """Manager grant/revoke uses current DB roles; admin demotion stays protected."""
    for email in ("operator@example.com", "manager@example.com"):
        assert (
            integration_client.post(
                "/api/v1/auth/signup", json=build_signup_payload(email=email)
            ).status_code
            == 200
        )
    login = integration_client.post(
        "/api/v1/auth/login", json=build_login_payload(email="manager@example.com")
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    endpoint = "/api/v1/auth/admin/users"
    assert integration_client.get(endpoint, headers=headers).status_code == 403
    asyncio.run(change_role("operator@example.com", UserRole.ADMIN))
    with pytest.raises(ValueError, match="last active admin"):
        asyncio.run(change_role("operator@example.com", UserRole.MANAGER))
    asyncio.run(change_role("manager@example.com", UserRole.MANAGER))
    response = integration_client.get(endpoint, params={"role": "manager"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["summary"]["manager_users"] == 1
    # No role mutation endpoint is exposed to managers (or ordinary HTTP clients).
    assert (
        integration_client.patch(endpoint, headers=headers, json={"role": "admin"}).status_code
        == 405
    )
    asyncio.run(change_role("manager@example.com", UserRole.USER))
    assert integration_client.get(endpoint, headers=headers).status_code == 403

    async def audit():
        async with get_db() as db:
            return list(
                (await db.scalars(select(RoleChangeAudit).order_by(RoleChangeAudit.id))).all()
            )

    events = asyncio.run(audit())
    assert [(event.previous_role, event.new_role) for event in events] == [
        ("user", "admin"),
        ("user", "manager"),
        ("manager", "user"),
    ]
    assert all(event.operator.startswith("cli:") for event in events)


@pytest.mark.primary_data
def test_config_renews_bootstrap_token_after_time_passes(integration_client, monkeypatch):
    """Config recovery must mint a usable token instead of replaying an expired startup token."""
    import importlib
    from datetime import UTC, datetime, timedelta

    from jose import jwt

    token_module = importlib.import_module("app.modules.auth.session.infrastructure.token_provider")
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(application_config, "BOOTSTRAP_USER_EMAIL", "renewal@example.com")
    user = UserResponse.model_validate(asyncio.run(initialize()))
    monkeypatch.setattr(integration_client.app.state, "bootstrap_user", user)
    now = datetime.now(UTC)

    class EarlierClock:
        @staticmethod
        def now(tz):
            return now - timedelta(minutes=session_config.ACCESS_TOKEN_EXPIRE_MINUTES + 1)

    monkeypatch.setattr(token_module, "datetime", EarlierClock)
    old = integration_client.get("/config").json()["bootstrap_access_token"]
    assert jwt.get_unverified_claims(old)["exp"] < now.timestamp()
    monkeypatch.setattr(token_module, "datetime", datetime)
    response = integration_client.get("/config")
    new = response.json()["bootstrap_access_token"]
    assert response.headers["cache-control"] == "no-store"
    assert new != old
    assert (
        integration_client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {new}"}
        ).status_code
        == 200
    )


@pytest.mark.primary_data
def test_config_reads_updated_bootstrap_shortcuts(integration_client, monkeypatch):
    """Scenario: login-free reload reads current DB shortcuts rather than the startup snapshot."""

    # Given: the dedicated development bootstrap account.
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(application_config, "BOOTSTRAP_USER_EMAIL", "shortcuts@example.com")
    user = UserResponse.model_validate(asyncio.run(initialize()))
    monkeypatch.setattr(integration_client.app.state, "bootstrap_user", user)
    config = integration_client.get("/config").json()
    keys = {
        "toggleSidebar": ["b"],
        "openSettings": ["mod", ","],
        "openProfile": ["mod", "shift", "p"],
    }
    # When: saving after startup.
    response = integration_client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {config['bootstrap_access_token']}"},
        json={"keyboard_shortcuts": keys},
    )
    # Then: config recovery returns the persisted settings.
    assert response.status_code == 200
    assert integration_client.get("/config").json()["bootstrap_user"]["keyboard_shortcuts"] == keys


@pytest.mark.primary_data
def test_production_checks_bearer_before_key_owner_and_key_after_match(
    integration_client, monkeypatch
):
    """A bootstrap bearer is blocked first, while a conflicting key fails owner matching first."""
    # Given: a regular account and a dedicated development account each have a token and a key.
    client = integration_client
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    assert client.post("/api/v1/auth/signup", json=build_signup_payload()).status_code == 200
    login = client.post("/api/v1/auth/login", json=build_login_payload()).json()
    regular = {"Authorization": f"Bearer {login['access_token']}"}
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(application_config, "BOOTSTRAP_USER_EMAIL", "local-only@example.com")
    user = UserResponse.model_validate(asyncio.run(initialize()))
    token = tokens.access_token(subject=str(user.id), email=user.email)
    bootstrap = {"Authorization": f"Bearer {token}"}

    def issue_key(headers):
        issued = client.post("/api/v1/api-keys", headers=headers, json={"name": "production-test"})
        assert issued.status_code == 200
        return {"X-API-Key": issued.json()["api_key"]}

    regular_key = issue_key(regular)
    bootstrap_key = issue_key(bootstrap)
    # When: the same credentials are presented in production.
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", True)
    monkeypatch.setattr(application_config, "APP_MODE", "production")
    # Then: only the bootstrap identity is restricted and error precedence stays stable.
    for headers in (regular, regular_key, {**regular, **regular_key}):
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    for headers, code in (
        ({**bootstrap, **regular_key}, "INSUFFICIENT_ROLE"),
        ({**regular, **bootstrap_key}, "API_KEY_USER_MISMATCH"),
    ):
        denied = client.get("/api/v1/auth/me", headers=headers)
        assert denied.status_code == 403
        assert denied.json()["detail"]["error"] == code


def test_development_account_access_skips_database(monkeypatch):
    """Development skips the entire bootstrap lookup transaction."""
    from unittest.mock import AsyncMock

    from app.usecases.request_access.authorize_account import authorize_account

    monkeypatch.setattr(application_config, "APP_MODE", "development")
    operation = AsyncMock()
    asyncio.run(authorize_account(user_id=17, operation=operation))
    operation.execute.assert_not_called()


@pytest.mark.primary_data
def test_bootstrap_welcome_failure_rolls_back_account_and_identity(integration_client, monkeypatch):
    from unittest.mock import AsyncMock

    from app.modules.notification.inbox.module import InboxModuleImpl

    email = "rollback-bootstrap@example.com"
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(application_config, "BOOTSTRAP_USER_EMAIL", email)
    monkeypatch.setattr(
        InboxModuleImpl, "welcome", AsyncMock(side_effect=RuntimeError("welcome failed"))
    )
    with pytest.raises(RuntimeError, match="welcome failed"):
        asyncio.run(initialize())

    async def verify():
        async with get_db() as db:
            assert await db.scalar(select(User.id).where(User.email == email)) is None
            assert (
                await db.scalar(select(AuthIdentity.id).where(AuthIdentity.identifier == email))
                is None
            )

    asyncio.run(verify())
