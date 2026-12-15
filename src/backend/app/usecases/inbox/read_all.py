from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.inbox.interface import InboxModule, InboxSummaryInfo


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    through_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    summary: InboxSummaryInfo


class ReadAll(BaseUseCase[Input, Output]):
    def __init__(self, inbox: InboxModule):
        self._inbox = inbox

    @transactional
    async def execute(self, data: Input) -> Output:
        await self._inbox.read_all(data.user_id, data.through_id)
        return Output(await self._inbox.summary(data.user_id))

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._inbox.changed(data.user_id)


@inject
async def read_all(
    user_id: int,
    through_id: int,
    *,
    operation: ReadAll,
    transactions: Transactions,
) -> InboxSummaryInfo:
    result = await transactions.execute(operation, Input(user_id, through_id))
    return result.summary
