from collections.abc import Mapping
from enum import StrEnum
from typing import Any, Protocol


class APIKeyRealtimeEventType(StrEnum):
    CREATED = "api_key.created"
    STATUS_UPDATED = "api_key.status_updated"
    DELETED = "api_key.deleted"


class KeyPublisher(Protocol):
    async def __call__(self, user_id: int, event: str, key: Mapping[str, Any]) -> None: ...
