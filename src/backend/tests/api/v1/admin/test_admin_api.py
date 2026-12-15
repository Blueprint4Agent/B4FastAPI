import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config.runtime import (
    application_config,
    billing_config,
    oauth_config,
    redis_config,
    storage_config,
)
from app.http.dependencies.authentication import get_current_user
from app.infrastructure.object_storage.provider import request_storage
from app.infrastructure.observability import health
from app.infrastructure.observability.interface import StatusProbe
from app.injection import container
from app.main import register_exception_handlers
from app.modules.admin.domain.ports import DemoCache
from app.modules.billing.interface import BillingModule
from app.routers.common.types import UserRole
from app.routers.v1.admin import AdminStatusResponse, router
from app.usecases.admin.status import GetStatus, Input as GetStatusInput
from app.usecases.health.get_readiness import get_readiness


async def status(storage=None):
    token = request_storage.set(storage)
    try:
        return AdminStatusResponse.model_validate(
            (await container().resolve(GetStatus).execute(GetStatusInput())).result
        )
    finally:
        request_storage.reset(token)


pytestmark = pytest.mark.api_test


@pytest.fixture(autouse=True)
def isolated_provider_checks(monkeypatch):
    from app.infrastructure.observability.integration_health import IntegrationHealth

    async def healthy():
        return None

    monkeypatch.setattr(
        "app.infrastructure.observability.provider.INTEGRATION_HEALTH", IntegrationHealth()
    )
    monkeypatch.setattr(
        "app.infrastructure.observability.provider.mail_transport.check_connection", healthy
    )


@pytest.mark.parametrize("role,expected", [("admin", 200), ("manager", 403), ("user", 403)])
def test_status_role_contract(monkeypatch, role, expected):
    """Scenario: only current administrators can inspect safe effective configuration."""
    # Given: the real role dependency and a safe dependency probe.
    from types import SimpleNamespace

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1/admin")
    from unittest.mock import AsyncMock

    app.state.object_storage = AsyncMock()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1, role=UserRole(role))

    async def healthy(*_):
        return {
            name: health.DependencyCheck(status="ok", latency_ms=1)
            for name in ("database", "redis")
        }

    monkeypatch.setattr("app.infrastructure.observability.provider.check_dependencies", healthy)
    # When: the protected read endpoint is requested.
    response = TestClient(app).get("/api/v1/admin/status")
    # Then: the role guard and no-store successful response are enforced.
    assert response.status_code == expected
    if expected == 200:
        assert response.headers["cache-control"] == "no-store"
        payload = response.json()
        assert payload["environment"]["admin_access"] == "admin_only"
        assert "DATABASE_URL" not in response.text
        assert "STRIPE_SECRET_KEY" not in response.text


def test_status_requires_authentication():
    """Scenario: anonymous requests cannot inspect server configuration."""
    # Given: an endpoint without dependency overrides.
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1/admin")
    # When / Then: missing credentials are rejected.
    assert TestClient(app).get("/api/v1/admin/status").status_code == 401


def test_dependency_timeout_and_failure_are_isolated(monkeypatch):
    """Scenario: a stalled database does not hide the cache failure or hang readiness."""

    # Given: one slow probe and one failed probe.
    async def slow(*_):
        await asyncio.sleep(1)
        return "ok"

    async def failed(*_):
        raise RuntimeError("private-connection-string")

    monkeypatch.setattr(health, "PROBE_TIMEOUT_SECONDS", 0.01)
    monkeypatch.setattr(health, "check_database", slow)
    monkeypatch.setattr(health, "check_redis", failed)
    # When: the shared readiness check runs.
    result = asyncio.run(get_readiness())
    # Then: each result is bounded and sanitized.
    assert result.status == "degraded"
    assert result.checks == {"database": "timeout", "redis": "failed"}


def test_environment_effective_flags(monkeypatch):
    """Scenario: effective feature modes do not leak provider credentials."""
    # Given: development with login and payment disabled.
    monkeypatch.setattr(application_config, "APP_MODE", "development")
    monkeypatch.setattr(application_config, "LOGIN_ENABLED", False)
    monkeypatch.setattr(oauth_config, "OAUTH_ENABLED", True)
    monkeypatch.setattr(billing_config, "STRIPE_ENABLED", False)
    monkeypatch.setattr(billing_config, "STRIPE_SECRET_KEY", "private-value-never-expose")

    async def healthy(*_):
        return {
            name: health.DependencyCheck(status="ok", latency_ms=1)
            for name in ("database", "redis")
        }

    monkeypatch.setattr("app.infrastructure.observability.provider.check_dependencies", healthy)
    # When: projecting the safe environment allowlist.
    result = asyncio.run(status())
    # Then: gates are effective and secrets never enter the schema.
    assert result.environment.developer_enabled
    assert not result.environment.oauth_enabled
    assert result.environment.oauth_providers == []
    assert result.environment.billing_mode == "disabled"
    assert result.environment_values.STRIPE_ENABLED is False
    assert result.environment_values.APP_MODE == "development"
    assert "private-value" not in result.model_dump_json()


def test_startup_evidence_is_not_inferred_from_enabled_flags(monkeypatch):
    """Scenario: enabled providers are not reported healthy without successful startup evidence."""
    from app.infrastructure.observability.startup_checks import STARTUP_CHECKS, record_startup_check

    # Given: no completed checks in a fresh process.
    monkeypatch.setattr("app.infrastructure.observability.provider.STARTUP_CHECKS", {})

    async def healthy(*_):
        return {
            name: health.DependencyCheck(status="ok", latency_ms=1)
            for name in ("database", "redis")
        }

    monkeypatch.setattr("app.infrastructure.observability.provider.check_dependencies", healthy)
    # When / Then: unknown evidence remains unverified, regardless of configuration.
    result = asyncio.run(status())
    assert all(check.status == "unverified" for check in result.startup_checks.values())
    # Given: a completed SMTP handshake and configuration-only OAuth check.
    monkeypatch.setattr("app.infrastructure.observability.provider.STARTUP_CHECKS", STARTUP_CHECKS)
    previous = STARTUP_CHECKS.copy()
    try:
        record_startup_check("email", "ok")
        record_startup_check("oauth", "configured")
        # When / Then: the different verification levels and their times are preserved.
        result = asyncio.run(status())
        assert result.startup_checks["email"].status == "ok"
        assert result.startup_checks["email"].checked_at is not None
        assert result.startup_checks["oauth"].status == "configured"
    finally:
        STARTUP_CHECKS.clear()
        STARTUP_CHECKS.update(previous)


def test_database_address_excludes_credentials_and_options(monkeypatch):
    """Scenario: administrators see the actual database host/port without its secret DSN."""
    from types import SimpleNamespace

    from sqlalchemy.engine import make_url

    # Given: a network database URL containing private credentials and options.
    engine = SimpleNamespace(
        dialect=SimpleNamespace(name="postgresql"),
        url=make_url(
            "postgresql+asyncpg://private-user:private-password@db.internal:5433/private-name?sslmode=require"
        ),
    )
    monkeypatch.setattr("app.infrastructure.observability.provider.get_engine", lambda: engine)
    monkeypatch.setattr(redis_config, "REDIS_IN_MEMORY", False)
    monkeypatch.setattr(
        redis_config, "REDIS_URL", "redis://private-user:private-password@cache.internal:6380/2"
    )

    async def healthy(*_):
        return {
            name: health.DependencyCheck(status="ok", latency_ms=1)
            for name in ("database", "redis")
        }

    monkeypatch.setattr("app.infrastructure.observability.provider.check_dependencies", healthy)
    # When: returning the safe status projection.
    result = asyncio.run(status())
    # Then: address metadata is separate from credentials/database name/query options.
    assert result.connections[1].host == "db.internal"
    assert result.connections[1].port == 5433
    assert result.connections[2].host == "cache.internal"
    assert result.connections[2].port == 6380
    assert "private-" not in result.model_dump_json()
    assert "sslmode" not in result.model_dump_json()


@pytest.mark.parametrize(
    "provider,endpoint,transport,port",
    [
        ("local", "", "filesystem", None),
        ("s3", "", "https", 443),
        (
            "r2",
            "https://private-account.example:8443/private-bucket?secret=private-token",
            "https",
            8443,
        ),
        ("supabase", "https://private-project.example/storage/v1/s3", "https", 443),
        ("s3", "http://private-host:9000", "http", 9000),
    ],
)
def test_storage_metadata_allowlist_and_cached_probe(
    monkeypatch, provider, endpoint, transport, port
):
    """Only safe connection metadata leaves the admin service; repeated reads share a probe."""
    from unittest.mock import AsyncMock

    monkeypatch.setattr(storage_config, "OBJECT_STORAGE_PROVIDER", provider)
    monkeypatch.setattr(storage_config, "OBJECT_STORAGE_S3_ENDPOINT_URL", endpoint)
    monkeypatch.setattr(storage_config, "OBJECT_STORAGE_S3_BUCKET", "private-bucket")
    monkeypatch.setattr(storage_config, "OBJECT_STORAGE_S3_ACCESS_KEY_ID", "private-access-key")
    storage = AsyncMock()

    async def run():
        first = await status(storage)
        second = await status(storage)
        return first, second

    first, second = asyncio.run(run())
    item = first.connections[-1]
    assert item.id == "object_storage"
    assert item.technology == provider
    assert item.transport == transport
    assert item.port == port
    assert item.host is None
    assert item.status == "ok"
    assert item.latency_ms is not None
    assert item.checked_at == second.connections[-1].checked_at
    assert "private-" not in first.model_dump_json()
    storage.check_connection.assert_awaited_once()


def test_storage_failure_is_sanitized_and_degrades_status(monkeypatch):
    """An unavailable storage provider leaves all other dependency rows observable."""
    from unittest.mock import AsyncMock

    storage = AsyncMock()
    storage.check_connection.side_effect = RuntimeError("private-token-and-endpoint")
    result = asyncio.run(status(storage))
    assert result.status == "degraded"
    assert result.connections[-1].status == "failed"
    assert len(result.connections) == 4
    assert "private-token" not in result.model_dump_json()


@pytest.mark.parametrize("enabled", [False, True])
def test_admin_billing_probe_is_gated_cached_and_sanitized(monkeypatch, enabled):
    from unittest.mock import AsyncMock

    billing = container().resolve(BillingModule)
    from app.routers.v1.billing_catalog import BillingConfigResponse

    config = BillingConfigResponse(enabled=enabled, livemode=False)
    monkeypatch.setattr(billing, "config", lambda: config)
    probe = AsyncMock(side_effect=RuntimeError("private provider response"))
    from importlib import import_module

    monkeypatch.setattr(
        import_module("app.usecases.admin.status"), "check_billing_connection", probe
    )
    checks = {
        name: health.DependencyCheck(status="ok", latency_ms=1) for name in ("database", "redis")
    }
    monkeypatch.setattr(
        "app.infrastructure.observability.provider.check_dependencies",
        AsyncMock(return_value=checks),
    )

    async def scenario():
        for _ in range(2):
            result = await status(AsyncMock())
            assert result.integration_checks["billing"].status == (
                "failed" if enabled else "disabled"
            )
            assert result.environment.billing_mode == ("test" if enabled else "disabled")
            assert "private provider response" not in result.model_dump_json()
            if enabled:
                assert result.status == "degraded"

    asyncio.run(scenario())
    assert probe.await_count == int(enabled)


def test_status_errors_are_public_codes_without_probe_details(monkeypatch):
    from unittest.mock import AsyncMock

    from app.http.dependencies.authentication import get_current_admin_user

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1/admin")
    app.dependency_overrides[get_current_admin_user] = lambda: object()
    monkeypatch.setattr(application_config, "DEMO_ENABLED", True)
    asyncio.run(container().resolve(DemoCache).reset())
    monkeypatch.setattr(
        container().resolve(StatusProbe),
        "read",
        AsyncMock(side_effect=RuntimeError("private details")),
    )
    with TestClient(app) as client:
        for path, code in (("status", "ADMIN_STATUS_FAILED"), ("demo/status", "ADMIN_DEMO_FAILED")):
            result = client.get("/api/v1/admin/" + path)
            assert result.status_code == 503
            assert code in result.text
            assert "private details" not in result.text
