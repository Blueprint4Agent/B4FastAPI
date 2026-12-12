from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from typing import Generic

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import DomainError
from app.common.transaction import is_transactional
from app.common.usecase import BaseUseCase, InputT, OutputT


class TransactionExecutor(Generic[InputT, OutputT]):
    """Bind a fresh operation and its repositories to one session per invocation."""

    def __init__(
        self,
        session: Callable[[], AbstractAsyncContextManager[AsyncSession]],
        build: Callable[[AsyncSession], Awaitable[BaseUseCase[InputT, OutputT]]],
        *,
        integrity_error: type[DomainError] | None = None,
    ):
        self._session = session
        self._build = build
        self._integrity_error = integrity_error

    async def execute(self, data: InputT) -> OutputT:
        async with self._session() as db:
            operation = await self._build(db)
            if not is_transactional(operation.execute):
                raise TypeError("Missing @transactional declaration")
            try:
                async with db.begin():
                    result = await operation.execute(data)
            except IntegrityError as error:
                if self._integrity_error is None:
                    raise
                raise self._integrity_error() from error
            await operation.after_commit(data, result)
            return result
