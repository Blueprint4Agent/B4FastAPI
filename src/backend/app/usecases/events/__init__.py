"""Stream events for the authenticated account."""

from collections.abc import AsyncIterator, Awaitable, Callable

from app.common.application import EventStream
from app.injection import inject
from app.usecases.contracts.account import UserResponse


@inject
def stream_events(
    *,
    current_user: UserResponse,
    is_disconnected: Callable[[], Awaitable[bool]],
    last_event_id: str | None,
    stream_user_events: EventStream,
) -> AsyncIterator[str]:
    return stream_user_events(
        user_id=current_user.id, is_disconnected=is_disconnected, last_event_id=last_event_id
    )
