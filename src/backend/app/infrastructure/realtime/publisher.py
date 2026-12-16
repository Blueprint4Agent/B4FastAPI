import asyncio
from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from app.common.logging import report_error
from app.infrastructure.realtime.events import build_realtime_event, user_channel
from app.infrastructure.realtime.interface import EventBus

NOTIFICATION_TIMEOUT_SECONDS = 2


async def publish_user_notification(
    *,
    event_bus: EventBus,
    user_id: int,
    event_type: StrEnum | str,
    payload: Mapping[str, Any] | None = None,
) -> None:
    """Best-effort UI notification after commit; never use for durable domain work."""
    event = build_realtime_event(event_type, payload)
    try:
        async with asyncio.timeout(NOTIFICATION_TIMEOUT_SECONDS):
            await event_bus.publish(user_channel(user_id), event.model_dump_json())
    except OSError as exc:
        report_error(exc, code="REALTIME_PUBLISH_FAILED")
