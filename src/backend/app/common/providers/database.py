"""Bind process settings and instrumentation without opening connections on import."""

from contextlib import AbstractAsyncContextManager
from functools import cache

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.common.transaction import Transactions
from app.config.runtime import database_config
from app.infrastructure.database.config import DatabaseConfig
from app.infrastructure.database.interface import CurrentSession, OpenSession
from app.infrastructure.database.session import Database
from app.infrastructure.observability.tracing import instrument_sqlalchemy_engine
from app.infrastructure.transaction import TransactionExecutor

_database: Database | None = None


def get_database() -> Database:
    global _database
    if _database is None:
        database = Database(DatabaseConfig.from_url(database_config.DATABASE_URL))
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


transactions = TransactionExecutor(get_db)


@cache
def provide_transactions() -> Transactions:
    return transactions


@cache
def provide_current_session() -> CurrentSession:
    return transactions.current_session


@cache
def provide_open_session() -> OpenSession:
    return get_db
