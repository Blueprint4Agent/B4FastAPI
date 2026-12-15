from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

from app.common.events import StreamItem

Receive = Callable[[float], Awaitable[str | None]]


class EventBus(Protocol):
    async def publish(self, channel: str, message: str) -> None:
        """Raise OSError if delivery fails."""
        ...

    def subscribe(self, channel: str) -> AbstractAsyncContextManager[Receive]: ...


class EventStream(Protocol):
    def __call__(
        self,
        *,
        user_id: int,
        is_disconnected: Callable[[], Awaitable[bool]],
        last_event_id: str | None,
    ) -> AsyncGenerator[StreamItem]: ...


class NotificationPublisher(Protocol):
    async def __call__(
        self, *, user_id: int, event_type: str, payload: Mapping[str, Any] | None = None
    ) -> None: ...
