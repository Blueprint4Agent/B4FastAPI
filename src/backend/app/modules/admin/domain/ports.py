from collections.abc import Awaitable, Callable
from typing import Protocol, TypeVar

T = TypeVar("T")


class DemoCache(Protocol):
    async def get(self, key: str, load: Callable[[], Awaitable[T]]) -> T: ...
    async def reset(self) -> None: ...


class StatusProbe(Protocol):
    async def read(
        self,
        *,
        email_enabled: bool,
        billing_enabled: bool,
        billing_probe: Callable[[], Awaitable[None]],
    ) -> dict: ...


class UserAlias(Protocol):
    def __call__(self, user_id: int) -> str: ...


class DemoEnabled(Protocol):
    def __call__(self) -> bool: ...
