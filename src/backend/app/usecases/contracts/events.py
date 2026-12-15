"""JSON data schemas carried inside SSE frames (not JSON HTTP responses)."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, RootModel

from app.common.events import RealtimeEvent
from app.modules.api_key.domain.events import APIKeyRealtimeEventType
from app.modules.inbox.domain.events import InboxRealtimeEventType
from app.usecases.contracts.developer_access import APIKeyResponse


class ConnectedPayload(BaseModel):
    user_id: int
    channel: str


class ConnectedEvent(RealtimeEvent):
    type: Literal["connected"]
    payload: ConnectedPayload


class PingEvent(RealtimeEvent):
    type: Literal["ping"]


class APIKeyEventPayload(BaseModel):
    api_key: APIKeyResponse


class APIKeyEvent(RealtimeEvent):
    type: Literal[
        APIKeyRealtimeEventType.CREATED,
        APIKeyRealtimeEventType.STATUS_UPDATED,
        APIKeyRealtimeEventType.DELETED,
    ]
    payload: APIKeyEventPayload


class InboxChangedEvent(RealtimeEvent):
    type: Literal[InboxRealtimeEventType.CHANGED]


class RealtimeStreamEvent(
    RootModel[
        Annotated[
            ConnectedEvent | PingEvent | APIKeyEvent | InboxChangedEvent,
            Field(discriminator="type"),
        ]
    ]
):
    pass
