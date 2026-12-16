from collections.abc import Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

Receive = Callable[[float], Awaitable[str | None]]


class EventBus(Protocol):
    async def publish(self, channel: str, message: str) -> None:
        """Raise OSError if delivery fails."""
        ...

    def subscribe(self, channel: str) -> AbstractAsyncContextManager[Receive]: ...


class NotificationPublisher(Protocol):
    async def __call__(
        self, *, user_id: int, event_type: str, payload: Mapping[str, Any] | None = None
    ) -> None: ...
