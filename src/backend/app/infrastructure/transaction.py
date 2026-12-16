from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from contextvars import ContextVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import DomainError


class TransactionExecutor:
    def __init__(self, session: Callable[[], AbstractAsyncContextManager[AsyncSession]]):
        self._session = session
        self._current: ContextVar[AsyncSession] = ContextVar("transaction_session")

    def current_session(self) -> AsyncSession:
        return self._current.get()

    @asynccontextmanager
    async def scope(
        self, *, integrity_error: type[DomainError] | None = None
    ) -> AsyncIterator[None]:
        async with self._session() as db:
            token = self._current.set(db)
            try:
                async with db.begin():
                    yield
            except IntegrityError as error:
                if integrity_error is None:
                    raise
                raise integrity_error() from error
            finally:
                self._current.reset(token)
