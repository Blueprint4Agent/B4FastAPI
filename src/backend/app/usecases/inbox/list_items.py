from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.notification.inbox.interface import InboxItemInfo, InboxModule, InboxSummaryInfo


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    page: int
    page_size: int
    unread_only: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    items: tuple[InboxItemInfo, ...]
    total: int
    page: int
    page_size: int
    summary: InboxSummaryInfo


class ListItems(BaseUseCase[Input, Output]):
    def __init__(self, inbox: InboxModule):
        self._inbox = inbox

    @transactional
    async def execute(self, data: Input) -> Output:
        items, total = await self._inbox.items(
            data.user_id, data.page, data.page_size, data.unread_only
        )
        summary = await self._inbox.summary(data.user_id)
        return Output(items, total, data.page, data.page_size, summary)
