from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from typing import Protocol

Receive = Callable[[float], Awaitable[str | None]]


class EventBus(Protocol):
    async def publish(self, channel: str, message: str) -> None:
        """Raise OSError if delivery fails."""
        ...

    def subscribe(self, channel: str) -> AbstractAsyncContextManager[Receive]: ...
