import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import text

from app.config.runtime import database_config
from app.infrastructure.database import provider as database
from app.infrastructure.database.config import DatabaseConfig
from app.infrastructure.database.exceptions import DatabaseConfigurationError
from app.infrastructure.redis import client as redis_adapter
from app.infrastructure.redis.client import RedisClient
from app.infrastructure.redis.config import RedisConfig
from app.infrastructure.redis.exceptions import RedisConfigurationError


def test_session_scope_and_reopening_database(monkeypatch, tmp_path):
    """Scenario: reuse the engine but never share a session between units of work."""
    monkeypatch.setattr(database, "_database", None)
    monkeypatch.setattr(
        database_config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'scope.db'}"
    )

    async def exercise():
        engine = database.get_engine()
        try:
            async with database.get_db() as first, database.get_db() as second:
                assert first is not second
                assert first.bind is second.bind is engine
                assert await first.scalar(text("PRAGMA foreign_keys")) == 1
            await database.dispose_db()
            assert database.get_engine() is not engine
        finally:
            await database.dispose_db()

    asyncio.run(exercise())


def test_concurrent_first_access_shares_client_and_cleanup(monkeypatch):
    """Scenario: callers wait for the first probe and never see a partially opened client."""

    async def exercise():
        started = asyncio.Event()
        release = asyncio.Event()

        async def probe():
            started.set()
            await release.wait()

        first, second = AsyncMock(), AsyncMock()
        first.ping.side_effect = probe
        connect = Mock(side_effect=[first, second])
        monkeypatch.setattr(redis_adapter, "_connect", connect)
        resource = RedisClient(lambda: RedisConfig(None, in_memory=True))
        one = asyncio.create_task(resource.get_client())
        await asyncio.wait_for(started.wait(), timeout=2)
        two = asyncio.create_task(resource.get_client())
        await asyncio.sleep(0)
        assert not resource.is_open
        assert not two.done()
        release.set()
        assert await one is await two is first
        connect.assert_called_once()
        await resource.close()
        await resource.close()
        first.aclose.assert_awaited_once()
        assert await resource.get_client() is second
        await resource.close()
        second.aclose.assert_awaited_once()

    asyncio.run(exercise())


def test_configuration_validation_and_redaction():
    with pytest.raises(DatabaseConfigurationError):
        DatabaseConfig.from_url(None)
    with pytest.raises(RedisConfigurationError):
        RedisConfig(None, in_memory=False)
    assert "private" not in repr(DatabaseConfig.from_url("sqlite:///private"))
    assert "private" not in repr(RedisConfig("redis://private", in_memory=False))


def test_discovered_providers_preserve_resource_lifetimes():
    """Scenario: shared clients stay stable while storage follows the active request."""
    from app.infrastructure.celery.interface import TaskPublisher
    from app.infrastructure.celery.provider import task_publisher
    from app.infrastructure.database.interface import OpenSession
    from app.infrastructure.mail.interface import MailTransport
    from app.infrastructure.mail.provider import mail_transport
    from app.infrastructure.object_storage.base import ActiveStorage
    from app.infrastructure.object_storage.provider import request_storage
    from app.infrastructure.redis.interface import RedisSource
    from app.infrastructure.redis.provider import get_redis_client
    from app.injection import container

    # Given: the application discovers shared resources without a registration list.
    resources = container()
    assert resources.resolve(OpenSession) is database.get_db
    assert resources.resolve(RedisSource) is get_redis_client
    assert resources.resolve(TaskPublisher) is task_publisher
    assert resources.resolve(MailTransport) is mail_transport

    # When: two requests have different storage clients.
    for client in (Mock(), Mock()):
        token = request_storage.set(client)
        try:
            assert resources.resolve(ActiveStorage).client is client
        finally:
            request_storage.reset(token)

    # Then: neither client is retained outside the request.
    with pytest.raises(RuntimeError, match="outside the application lifespan"):
        resources.resolve(ActiveStorage)
