from app.core.realtime import APIKeyRealtimeEventType
from app.core.realtime.publisher import publish_user_notification
from app.core.realtime.sse import stream_user_events as stream_user_events
from app.modules.api_key.interface import APIKeyInfo
from app.usecases.contracts.developer_access import APIKeyResponse


async def publish_key(user_id: int, event: APIKeyRealtimeEventType, key: APIKeyInfo) -> None:
    public = APIKeyResponse.model_validate(key)
    await publish_user_notification(
        user_id=user_id, event_type=event, payload={"api_key": public.model_dump(mode="json")}
    )
