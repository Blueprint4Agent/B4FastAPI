from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.notification.inbox.interface import InboxModule, InboxSummaryInfo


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
