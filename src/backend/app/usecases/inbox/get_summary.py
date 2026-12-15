from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject, transactional
from app.modules.inbox.interface import InboxModule, InboxSummaryInfo


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    summary: InboxSummaryInfo


class GetSummary(BaseUseCase[Input, Output]):
    def __init__(self, inbox: InboxModule):
        self._inbox = inbox

    @transactional
    async def execute(self, data: Input) -> Output:
        return Output(await self._inbox.summary(data.user_id))


@inject
async def summary(user_id: int, *, operation: GetSummary) -> InboxSummaryInfo:
    result = await operation.execute(Input(user_id))
    return result.summary
