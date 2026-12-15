from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from typing import Any, Protocol

from app.common.events import StreamItem


class ApplicationInfo(Protocol):
    def public_paths(self) -> tuple[str, str]: ...
    def bootstrap_profile(self) -> tuple[str, str]: ...


class KeyPublisher(Protocol):
    async def __call__(self, user_id: int, event: str, key: Mapping[str, Any]) -> None: ...


class EventStream(Protocol):
    def __call__(
        self,
        *,
        user_id: int,
        is_disconnected: Callable[[], Awaitable[bool]],
        last_event_id: str | None,
    ) -> AsyncGenerator[StreamItem]: ...


class TokenCleanup(Protocol):
    async def __call__(self, operation: Awaitable[object], user_id: int) -> None: ...


class NotificationPublisher(Protocol):
    async def __call__(
        self, *, user_id: int, event_type: str, payload: Mapping[str, Any] | None = None
    ) -> None: ...
