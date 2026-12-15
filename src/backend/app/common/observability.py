from collections.abc import Callable
from typing import Protocol


class OperationObserver(Protocol):
    def __call__(self, operation: str) -> Callable: ...
