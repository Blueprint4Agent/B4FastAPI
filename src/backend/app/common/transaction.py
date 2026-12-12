from collections.abc import Callable
from typing import TypeVar

F = TypeVar("F", bound=Callable)


def transactional(function: F) -> F:
    function.__transactional__ = True
    return function


def is_transactional(function: Callable) -> bool:
    return getattr(function, "__transactional__", False) is True
