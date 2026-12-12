import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import text

from app.bootstrap import dependencies
from app.core.config.settings import SETTINGS
from app.infrastructure.database.config import DatabaseConfig
from app.infrastructure.database.exceptions import DatabaseConfigurationError
from app.infrastructure.redis import client as redis_adapter
from app.infrastructure.redis.client import RedisClient
from app.infrastructure.redis.config import RedisConfig
from app.infrastructure.redis.exceptions import RedisConfigurationError


def test_session_scope_and_reopening_database(monkeypatch, tmp_path):
    """Scenario: reuse the engine but never share a session between units of work."""
    monkeypatch.setattr(dependencies, "_database", None)
    monkeypatch.setattr(SETTINGS, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'scope.db'}")

    async def exercise():
        engine = dependencies.get_engine()
        try:
            async with dependencies.get_db() as first, dependencies.get_db() as second:
                assert first is not second
                assert first.bind is second.bind is engine
                assert await first.scalar(text("PRAGMA foreign_keys")) == 1
            await dependencies.dispose_db()
            assert dependencies.get_engine() is not engine
        finally:
            await dependencies.dispose_db()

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
