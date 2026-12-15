from collections.abc import Mapping
from typing import Any

from app.common.events import RealtimeEvent, RealtimeEventType


def build_realtime_event(
    event_type: RealtimeEventType | str,
    payload: Mapping[str, Any] | None = None,
) -> RealtimeEvent:
    return RealtimeEvent(type=str(event_type), payload=dict(payload or {}))


def user_channel(user_id: int) -> str:
    return f"realtime:user:{user_id}"
