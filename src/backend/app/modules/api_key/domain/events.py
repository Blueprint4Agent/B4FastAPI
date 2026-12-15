from enum import StrEnum
from typing import Protocol

from app.modules.api_key.interface import APIKeyInfo


class APIKeyRealtimeEventType(StrEnum):
    CREATED = "api_key.created"
    STATUS_UPDATED = "api_key.status_updated"
    DELETED = "api_key.deleted"


class KeyPublisher(Protocol):
    async def __call__(self, user_id: int, event: str, key: APIKeyInfo) -> None: ...
