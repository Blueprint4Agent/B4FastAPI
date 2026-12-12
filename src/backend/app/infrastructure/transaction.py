from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from contextvars import ContextVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import DomainError
from app.common.transaction import is_transactional
from app.common.usecase import BaseUseCase, InputT, OutputT


class TransactionExecutor:
    def __init__(self, session: Callable[[], AbstractAsyncContextManager[AsyncSession]]):
        self._session = session
        self._current: ContextVar[AsyncSession] = ContextVar("transaction_session")

    def current_session(self) -> AsyncSession:
        return self._current.get()

    async def execute(
        self,
        operation: BaseUseCase[InputT, OutputT],
        data: InputT,
        *,
        integrity_error: type[DomainError] | None = None,
    ) -> OutputT:
        if not is_transactional(operation.execute):
            raise TypeError("Missing @transactional declaration")
        async with self._session() as db:
            token = self._current.set(db)
            try:
                async with db.begin():
                    result = await operation.execute(data)
            except IntegrityError as error:
                if integrity_error is None:
                    raise
                raise integrity_error() from error
            finally:
                self._current.reset(token)
        await operation.after_commit(data, result)
        return result
