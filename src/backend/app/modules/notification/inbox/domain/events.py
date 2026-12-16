from enum import StrEnum
from typing import Protocol


class InboxRealtimeEventType(StrEnum):
    CHANGED = "inbox.changed"


class InboxPublisher(Protocol):
    async def __call__(self, user_id: int) -> None: ...
