"""Stream events for the authenticated account."""

from collections.abc import AsyncIterator, Awaitable, Callable

from app.bindings.events import stream_user_events
from app.usecases.contracts.account import UserResponse


def stream_events(
    *,
    current_user: UserResponse,
    is_disconnected: Callable[[], Awaitable[bool]],
    last_event_id: str | None,
) -> AsyncIterator[str]:
    return stream_user_events(
        user_id=current_user.id, is_disconnected=is_disconnected, last_event_id=last_event_id
    )
