from collections.abc import Awaitable, Callable
from typing import Protocol, TypeVar

T = TypeVar("T")


class DemoCache(Protocol):
    async def get(self, key: str, load: Callable[[], Awaitable[T]]) -> T: ...
    async def reset(self) -> None: ...


class UserAlias(Protocol):
    def __call__(self, user_id: int) -> str: ...


class DemoEnabled(Protocol):
    def __call__(self) -> bool: ...
