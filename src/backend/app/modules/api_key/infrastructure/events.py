from pydantic import TypeAdapter

from app.infrastructure.realtime.interface import NotificationPublisher
from app.modules.api_key.domain.events import KeyPublisher
from app.modules.api_key.interface import APIKeyInfo

_key_data = TypeAdapter(APIKeyInfo)
_EVENT_FIELDS = {
    "id",
    "name",
    "key_prefix",
    "created_at",
    "request_count",
    "last_used_at",
    "expires_at",
    "revoked_at",
}


class RealtimeKeyPublisher(KeyPublisher):
    def __init__(self, publish: NotificationPublisher):
        self._publish = publish

    async def __call__(self, user_id: int, event: str, key: APIKeyInfo) -> None:
        await self._publish(
            user_id=user_id,
            event_type=event,
            payload={"api_key": _key_data.dump_python(key, mode="json", include=_EVENT_FIELDS)},
        )
