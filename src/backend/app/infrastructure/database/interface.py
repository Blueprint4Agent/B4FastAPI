from contextlib import AbstractAsyncContextManager
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession


class CurrentSession(Protocol):
    def __call__(self) -> AsyncSession: ...


class OpenSession(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[AsyncSession]: ...
