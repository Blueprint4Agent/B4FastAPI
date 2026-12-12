from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .base import Base
from .config import DatabaseConfig


class Database:
    """One engine and session factory, with a separate session per unit of work."""

    def __init__(self, config: DatabaseConfig):
        sqlite = config.url.startswith("sqlite+aiosqlite")
        self.engine = create_async_engine(config.url, pool_pre_ping=not sqlite)
        if sqlite:

            @event.listens_for(self.engine.sync_engine, "connect")
            def enable_foreign_keys(connection, _record):
                cursor = connection.cursor()
                try:
                    cursor.execute("PRAGMA foreign_keys=ON")
                finally:
                    cursor.close()

        self.session_factory = async_sessionmaker(
            self.engine, autoflush=False, expire_on_commit=False
        )

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        async with self.session_factory() as session:
            yield session

    async def initialize(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        await self.engine.dispose()
