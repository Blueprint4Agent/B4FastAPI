from collections.abc import Callable
from typing import Protocol, TypeVar

from .exceptions import DomainError
from .usecase import BaseUseCase, InputT, OutputT

F = TypeVar("F", bound=Callable)


def transactional(function: F) -> F:
    function.__transactional__ = True
    return function


def is_transactional(function: Callable) -> bool:
    return getattr(function, "__transactional__", False) is True


class Transactions(Protocol):
    async def execute(
        self,
        operation: BaseUseCase[InputT, OutputT],
        data: InputT,
        *,
        integrity_error: type[DomainError] | None = None,
    ) -> OutputT: ...
