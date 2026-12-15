from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.inbox.interface import InboxItemInfo, InboxModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    notification_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    item: InboxItemInfo


class ReadItem(BaseUseCase[Input, Output]):
    def __init__(self, inbox: InboxModule):
        self._inbox = inbox

    @transactional
    async def execute(self, data: Input) -> Output:
        return Output(await self._inbox.read(data.user_id, data.notification_id))

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._inbox.changed(data.user_id)


@errors("INBOX_NOT_FOUND")
@inject
async def read(
    user_id: int,
    notification_id: int,
    *,
    operation: ReadItem,
    transactions: Transactions,
) -> InboxItemInfo:
    result = await transactions.execute(operation, Input(user_id, notification_id))
    return result.item
