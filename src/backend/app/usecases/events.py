"""Stream events for the authenticated account."""

from collections.abc import AsyncGenerator, Awaitable, Callable

from app.common.events import StreamItem
from app.infrastructure.realtime.interface import EventStream
from app.injection import inject


@inject
def stream_events(
    *,
    user_id: int,
    is_disconnected: Callable[[], Awaitable[bool]],
    last_event_id: str | None,
    stream_user_events: EventStream,
) -> AsyncGenerator[StreamItem]:
    return stream_user_events(
        user_id=user_id, is_disconnected=is_disconnected, last_event_id=last_event_id
    )
