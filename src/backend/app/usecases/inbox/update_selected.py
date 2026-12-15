from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.inbox.interface import InboxModule, InboxSummaryInfo


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    notification_ids: tuple[int, ...]
    remove: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    summary: InboxSummaryInfo


class UpdateSelected(BaseUseCase[Input, Output]):
    def __init__(self, inbox: InboxModule):
        self._inbox = inbox

    @transactional
    async def execute(self, data: Input) -> Output:
        await self._inbox.update_selected(data.user_id, data.notification_ids, remove=data.remove)
        return Output(await self._inbox.summary(data.user_id))

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._inbox.changed(data.user_id)


@inject
async def update_selected(
    user_id: int,
    notification_ids: list[int],
    *,
    remove: bool,
    operation: UpdateSelected,
    transactions: Transactions,
) -> InboxSummaryInfo:
    data = Input(user_id, tuple(notification_ids), remove)
    result = await transactions.execute(operation, data)
    return result.summary
