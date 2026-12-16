import asyncio
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

import app.infrastructure.database.provider as database
from app.config.runtime import (
    application_config,
    billing_config,
    database_config,
    mail_config,
    redis_config,
    storage_config,
)
from app.infrastructure.redis.provider import redis_manager
from app.injection import container
from app.modules.auth.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.auth.credential.infrastructure.schema import Credential
from app.modules.auth.identity.infrastructure.schema import AuthIdentity
from app.modules.notification.outbox.domain.publisher import OutboxWakeup
from app.modules.user.common.infrastructure.schema import User
from app.routers.common.responses import UserResponse
from app.routers.common.types import UserRole
from tests.fixtures.scenario_seed_data import (
    DEFAULT_SEED_PROFILE,
    SeedProfileSchema,
)


@pytest.fixture(autouse=True)
def isolate_object_storage(monkeypatch, tmp_path):
    """Tests never use a developer's local files or remote storage credentials."""
    monkeypatch.setattr(storage_config, "OBJECT_STORAGE_PROVIDER", "local")
    monkeypatch.setattr(storage_config, "OBJECT_STORAGE_LOCAL_ROOT", tmp_path / "objects")


@pytest.fixture(autouse=True)
def isolate_lifecycle_notification_publication(monkeypatch):
    """Lifecycle tests must not wake a developer's external worker/database."""
    monkeypatch.setattr(container().resolve(OutboxWakeup), "wake_lifecycle", AsyncMock())


@pytest.fixture(autouse=True)
def stripe_disabled_by_default(monkeypatch):
    """Tests opt in with a mocked provider; never probe a developer's Stripe account."""
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", False)
    monkeypatch.setattr(billing_config, "STRIPE_PORTAL_CONFIGURATION_ID", "")
    monkeypatch.setattr(billing_config, "STRIPE_PUBLISHABLE_KEY", "")
    monkeypatch.setattr(
        billing_config,
        "STRIPE_CHECKOUT_SUCCESS_URL",
        "http://localhost:5173/settings?checkout={CHECKOUT_SESSION_ID}",
    )
    monkeypatch.setattr(billing_config, "STRIPE_CHECKOUT_CANCEL_URL", "http://localhost:5173/plans")
    for interval in ("MONTHLY", "ANNUAL"):
        for currency in ("KRW", "USD"):
            monkeypatch.setattr(
                billing_config,
                f"STRIPE_{interval}_{currency}_PRICE_ID",
                f"price_{interval}_{currency}",
            )
    for tier in ("PLUS", "PRO"):
        for interval in ("MONTHLY", "ANNUAL"):
            for currency in ("KRW", "USD"):
                monkeypatch.setattr(
                    billing_config, f"STRIPE_{tier}_{interval}_{currency}_PRICE_ID", ""
                )


@pytest.fixture
def sample_user() -> UserResponse:
    return UserResponse(
        id=1,
        email="tester@example.com",
        name="Tester",
        role=UserRole.USER,
        profile_image_url=None,
        oauth_providers=[],
        is_verified=True,
        created_at=datetime.now(UTC),
    )


@pytest.fixture
def sample_admin_user() -> UserResponse:
    return UserResponse(
        id=99,
        email="admin@example.com",
        name="Admin",
        role=UserRole.ADMIN,
        profile_image_url=None,
        oauth_providers=[],
        is_verified=True,
        created_at=datetime.now(UTC),
    )


@pytest.fixture
def integration_client(tmp_path: Path, monkeypatch):
    """Integration harness with deterministic auth defaults (email disabled)."""
    original_database_url = database_config.DATABASE_URL
    original_email_enabled = mail_config.EMAIL_ENABLED
    original_login_enabled = application_config.LOGIN_ENABLED
    test_db_url = f"sqlite+aiosqlite:///{(tmp_path / 'integration.db').as_posix()}"

    object.__setattr__(database_config, "DATABASE_URL", test_db_url)
    object.__setattr__(application_config, "LOGIN_ENABLED", True)
    object.__setattr__(mail_config, "EMAIL_ENABLED", False)
    monkeypatch.setattr("app.infrastructure.mail.provider.mail_transport.send", AsyncMock())
    monkeypatch.setattr("app.infrastructure.mail.provider.mail_transport.initialize", AsyncMock())

    asyncio.run(database.dispose_db())
    asyncio.run(redis_manager.close())

    from app.main import create_app

    app = create_app()
    try:
        with TestClient(app) as client:
            yield client
    finally:
        asyncio.run(redis_manager.close())
        object.__setattr__(database_config, "DATABASE_URL", original_database_url)
        object.__setattr__(mail_config, "EMAIL_ENABLED", original_email_enabled)
        object.__setattr__(application_config, "LOGIN_ENABLED", original_login_enabled)
        asyncio.run(database.dispose_db())


@pytest.fixture
def email_enabled_integration_client(tmp_path: Path, monkeypatch):
    """Integration harness for EMAIL_ENABLED=true flow (provider mocked to null sender)."""
    # Real broker/SMTP coverage lives in the worker tests; API flows record publication.
    published_mail = []

    async def capture_publish(name, *, payload):
        published_mail.append((name, payload))
        return "test-mail-task"

    monkeypatch.setattr(
        "app.infrastructure.celery.provider.task_publisher.publish", capture_publish
    )
    original_database_url = database_config.DATABASE_URL
    original_email_enabled = mail_config.EMAIL_ENABLED
    original_login_enabled = application_config.LOGIN_ENABLED
    test_db_url = f"sqlite+aiosqlite:///{(tmp_path / 'integration-email-enabled.db').as_posix()}"

    object.__setattr__(database_config, "DATABASE_URL", test_db_url)
    object.__setattr__(application_config, "LOGIN_ENABLED", True)
    object.__setattr__(mail_config, "EMAIL_ENABLED", True)
    monkeypatch.setattr("app.infrastructure.mail.provider.mail_transport.send", AsyncMock())
    monkeypatch.setattr("app.infrastructure.mail.provider.mail_transport.initialize", AsyncMock())

    asyncio.run(database.dispose_db())
    asyncio.run(redis_manager.close())

    from app.main import create_app

    app = create_app()
    try:
        with TestClient(app) as client:
            client.published_mail = published_mail
            yield client
    finally:
        asyncio.run(redis_manager.close())
        object.__setattr__(database_config, "DATABASE_URL", original_database_url)
        object.__setattr__(mail_config, "EMAIL_ENABLED", original_email_enabled)
        object.__setattr__(application_config, "LOGIN_ENABLED", original_login_enabled)
        asyncio.run(database.dispose_db())


async def _seed_default_users(
    *,
    seed_profile: SeedProfileSchema = DEFAULT_SEED_PROFILE,
) -> None:
    session_factory = database.get_session_factory()
    shared_password_hash = await StoredPasswordHasher().hash(seed_profile.primary_user.password)

    async with session_factory() as session:
        seed_users: list[User] = []

        primary_user = User(
            email=seed_profile.primary_user.email,
            name=seed_profile.primary_user.name,
            role=seed_profile.primary_user.role,
            is_verified=seed_profile.primary_user.is_verified,
        )
        seed_users.append(primary_user)

        start_index = seed_profile.existing_user_start_index
        end_index = start_index + seed_profile.existing_user_count
        for index in range(start_index, end_index):
            email = f"{seed_profile.existing_user_email_prefix}-{index:02d}@example.com"
            user = User(
                email=email,
                name=f"{seed_profile.existing_user_name_prefix} {index:02d}",
                role=seed_profile.existing_user_role,
                is_verified=True,
            )
            seed_users.append(user)

        session.add_all(seed_users)
        await session.flush()
        for user in seed_users:
            session.add(Credential(user_id=user.id, password_hash=shared_password_hash))
            session.add(AuthIdentity(user_id=user.id, provider="email", identifier=user.email))
        await session.commit()


@pytest.fixture
def seeded_integration_client(integration_client: TestClient):
    asyncio.run(_seed_default_users())
    yield integration_client


@pytest.fixture
def seeded_primary_client(integration_client: TestClient):
    """An existing principal without unrelated bulk records; full scenarios keep the default profile."""
    asyncio.run(
        _seed_default_users(seed_profile=replace(DEFAULT_SEED_PROFILE, existing_user_count=0))
    )
    yield integration_client


@pytest.fixture
def isolated_account_codes(monkeypatch):
    """Match Redis challenge lifetime to each disposable account database."""
    monkeypatch.setattr(redis_config, "REDIS_IN_MEMORY", True)
