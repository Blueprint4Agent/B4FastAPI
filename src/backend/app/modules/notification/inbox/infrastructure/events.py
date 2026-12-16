from app.infrastructure.realtime.interface import NotificationPublisher

from ..domain.events import InboxPublisher, InboxRealtimeEventType


class RealtimeInboxPublisher(InboxPublisher):
    def __init__(self, publish: NotificationPublisher):
        self._publish = publish

    async def __call__(self, user_id: int) -> None:
        await self._publish(user_id=user_id, event_type=InboxRealtimeEventType.CHANGED)
