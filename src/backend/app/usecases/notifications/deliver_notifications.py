from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.notification.outbox.interface import OutboxModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class DeliverNotifications(BaseUseCase[Input, Output]):
    def __init__(self, outbox: OutboxModule):
        self._outbox = outbox

    async def execute(self, data: Input) -> Output:
        await self._outbox.deliver_pending()
        return Output()


@inject
async def deliver_notifications(*, operation: DeliverNotifications) -> None:
    await operation.execute(Input())
