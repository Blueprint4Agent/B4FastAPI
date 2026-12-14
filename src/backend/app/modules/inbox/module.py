from collections.abc import Awaitable, Callable

from .domain.message import Message
from .domain.welcome import Welcome
from .exceptions import InboxItemNotFound
from .interface import InboxItemInfo, InboxModule, InboxSummaryInfo
from .repository import InboxRepository


class InboxModuleImpl(InboxModule):
    def __init__(
        self,
        repository: InboxRepository,
        welcome: Welcome,
        publish: Callable[[int], Awaitable[None]],
    ):
        self._repository = repository
        self._welcome = welcome
        self._publish = publish

    async def welcome(self, user_id: int) -> None:
        self.record(
            user_id=user_id,
            kind="welcome",
            title=self._welcome.title,
            body=self._welcome.body,
            action_path="/home",
        )

    def record(
        self, *, user_id: int, kind: str, title: str, body: str, action_path: str | None = None
    ) -> None:
        self._repository.add(user_id, Message.create(kind, title, body, action_path))

    async def deliver(
        self, *, key: str, user_id: int, kind: str, title: str, body: str, action_path: str
    ) -> bool:
        message = Message.create(kind, title, body, action_path)
        return await self._repository.deliver(user_id, key, message)

    async def items(
        self, user_id: int, page: int, page_size: int, unread_only: bool
    ) -> tuple[tuple[InboxItemInfo, ...], int]:
        rows, total = await self._repository.items(user_id, page, page_size, unread_only)
        return tuple(InboxItemInfo(**row) for row in rows), total

    async def summary(self, user_id: int) -> InboxSummaryInfo:
        unread, latest = await self._repository.summary(user_id)
        return InboxSummaryInfo(unread, latest)

    async def read(self, user_id: int, notification_id: int) -> InboxItemInfo:
        row = await self._repository.read(user_id, notification_id)
        if row is None:
            raise InboxItemNotFound()
        return InboxItemInfo(**row)

    async def read_all(self, user_id: int, through_id: int) -> None:
        await self._repository.read_all(user_id, through_id)

    async def update_selected(
        self, user_id: int, notification_ids: tuple[int, ...], *, remove: bool
    ) -> None:
        await self._repository.update_selected(user_id, notification_ids, remove=remove)

    async def changed(self, user_id: int) -> None:
        await self._publish(user_id)
