from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class RealtimeEventType(StrEnum):
    CONNECTED = "connected"
    PING = "ping"


class RealtimeEvent(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: str = Field(default_factory=lambda: uuid4().hex)
    type: str
    version: str = "v1"
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))
    payload: dict[str, Any] = Field(default_factory=dict)


StreamItem = tuple[RealtimeEvent, int | None]


class EventStream(Protocol):
    def __call__(
        self,
        *,
        user_id: int,
        is_disconnected: Callable[[], Awaitable[bool]],
        last_event_id: str | None,
    ) -> AsyncGenerator[StreamItem]: ...
