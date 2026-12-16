from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class InboxItemInfo:
    id: int
    kind: str
    title: str
    body: str
    action_path: str | None
    created_at: datetime
    read_at: datetime | None


@dataclass(frozen=True, slots=True)
class InboxSummaryInfo:
    unread_count: int
    latest_id: int


class InboxModule(Protocol):
    async def welcome(self, user_id: int) -> None: ...
    def record(
        self, *, user_id: int, kind: str, title: str, body: str, action_path: str | None = None
    ) -> None: ...
    async def deliver(
        self, *, key: str, user_id: int, kind: str, title: str, body: str, action_path: str
    ) -> bool: ...
    async def items(
        self, user_id: int, page: int, page_size: int, unread_only: bool
    ) -> tuple[tuple[InboxItemInfo, ...], int]: ...
    async def summary(self, user_id: int) -> InboxSummaryInfo: ...
    async def read(self, user_id: int, notification_id: int) -> InboxItemInfo: ...
    async def read_all(self, user_id: int, through_id: int) -> None: ...
    async def update_selected(
        self, user_id: int, notification_ids: tuple[int, ...], *, remove: bool
    ) -> None: ...
    async def changed(self, user_id: int) -> None: ...
