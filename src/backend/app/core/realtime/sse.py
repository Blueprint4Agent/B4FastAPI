import time
from collections.abc import AsyncIterator, Awaitable, Callable

from pydantic import ValidationError

from app.common.providers.redis import event_bus
from app.config.runtime import realtime_config
from app.core.observability.logging import get_logger
from app.core.realtime.events import (
    RealtimeEvent,
    RealtimeEventType,
    build_realtime_event,
    encode_sse_event,
    user_channel,
)

logger = get_logger("app.core.realtime.sse")


async def stream_user_events(
    *,
    is_disconnected: Callable[[], Awaitable[bool]],
    user_id: int,
    last_event_id: str | None,
) -> AsyncIterator[str]:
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
        yield encode_sse_event(connected_event, retry_millis=retry_millis)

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
                    yield encode_sse_event(event)
                    continue

            now = time.monotonic()
            if now - last_heartbeat_at >= heartbeat_seconds:
                heartbeat = build_realtime_event(RealtimeEventType.PING)
                yield encode_sse_event(heartbeat)
                last_heartbeat_at = now
