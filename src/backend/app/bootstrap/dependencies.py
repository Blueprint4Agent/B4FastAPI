"""Bind process settings and instrumentation without opening connections on import."""

from contextlib import AbstractAsyncContextManager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config.settings import SETTINGS
from app.core.observability.tracing import instrument_sqlalchemy_engine
from app.infrastructure.database.config import DatabaseConfig
from app.infrastructure.database.session import Database
from app.infrastructure.redis.client import RedisClient
from app.infrastructure.redis.config import RedisConfig

redis_manager = RedisClient(lambda: RedisConfig(SETTINGS.REDIS_URL, SETTINGS.REDIS_IN_MEMORY))
_database: Database | None = None


def get_database() -> Database:
    global _database
    if _database is None:
        database = Database(DatabaseConfig.from_url(SETTINGS.DATABASE_URL))
        instrument_sqlalchemy_engine(database.engine)
        _database = database
    return _database


def get_engine() -> AsyncEngine:
    return get_database().engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return get_database().session_factory


def get_db() -> AbstractAsyncContextManager[AsyncSession]:
    return get_database().session()


async def init_db() -> None:
    await get_database().initialize()


async def dispose_db() -> None:
    global _database
    database, _database = _database, None
    if database is not None:
        await database.close()
