from app.core.realtime.domain_events.inbox import InboxRealtimeEventType
from app.core.realtime.publisher import publish_user_notification

from ..domain.events import InboxPublisher


class RealtimeInboxPublisher(InboxPublisher):
    async def __call__(self, user_id: int) -> None:
        await publish_user_notification(user_id=user_id, event_type=InboxRealtimeEventType.CHANGED)
