import time
from collections.abc import AsyncGenerator, Awaitable, Callable

from pydantic import ValidationError

from app.common.events import (
    RealtimeEvent,
    RealtimeEventType,
    StreamItem,
)
from app.common.logging import get_logger
from app.infrastructure.realtime.config import RealtimeConfig
from app.infrastructure.realtime.events import build_realtime_event, user_channel
from app.infrastructure.realtime.interface import EventBus

logger = get_logger("app.infrastructure.realtime.stream")


async def stream_user_events(
    *,
    event_bus: EventBus,
    realtime_config: RealtimeConfig,
    is_disconnected: Callable[[], Awaitable[bool]],
    user_id: int,
    last_event_id: str | None,
) -> AsyncGenerator[StreamItem]:
    heartbeat_seconds = max(5, realtime_config.SSE_HEARTBEAT_SECONDS)
    retry_millis = max(1000, realtime_config.SSE_RETRY_MILLIS)
    poll_seconds = 1.0

    if last_event_id:
        # Future extension point: replay by Last-Event-ID.
        logger.debug(
            "SSE reconnect requested (user_id=%s, last_event_id=%s).",
            user_id,
            last_event_id,
        )

    channel = user_channel(user_id)
    async with event_bus.subscribe(channel) as receive:
        last_heartbeat_at = time.monotonic()
        connected_event = build_realtime_event(
            RealtimeEventType.CONNECTED,
            {"user_id": user_id, "channel": channel},
        )
        yield connected_event, retry_millis

        while True:
            if await is_disconnected():
                logger.debug("SSE disconnected by client (user_id=%s).", user_id)
                break

            raw = await receive(poll_seconds)
            if raw is not None:
                try:
                    event = RealtimeEvent.model_validate_json(raw)
                except ValidationError:
                    logger.warning("Failed to decode realtime event payload.")
                else:
                    yield event, None
                    continue

            now = time.monotonic()
            if now - last_heartbeat_at >= heartbeat_seconds:
                heartbeat = build_realtime_event(RealtimeEventType.PING)
                yield heartbeat, None
                last_heartbeat_at = now
