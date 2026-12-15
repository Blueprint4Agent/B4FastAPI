from collections.abc import Mapping
from typing import Any

from app.infrastructure.realtime.interface import NotificationPublisher
from app.modules.api_key.domain.events import KeyPublisher


class RealtimeKeyPublisher(KeyPublisher):
    def __init__(self, publish: NotificationPublisher):
        self._publish = publish

    async def __call__(self, user_id: int, event: str, key: Mapping[str, Any]) -> None:
        await self._publish(user_id=user_id, event_type=event, payload={"api_key": key})
