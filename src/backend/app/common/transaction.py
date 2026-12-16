from contextlib import AbstractAsyncContextManager
from typing import Protocol

from .exceptions import DomainError


class Transactions(Protocol):
    def scope(
        self, *, integrity_error: type[DomainError] | None = None
    ) -> AbstractAsyncContextManager[None]: ...
