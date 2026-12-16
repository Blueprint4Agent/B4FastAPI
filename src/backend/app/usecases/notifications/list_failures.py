from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.notification.outbox.interface import NotificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    limit: int = 50


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    items: list[dict]


class ListFailures(BaseUseCase[Input, Output]):
    def __init__(self, notification: NotificationModule):
        self._notification = notification

    async def execute(self, data: Input) -> Output:
        return Output(await self._notification.failures(data.limit))


@inject
async def list_failures(limit: int = 50, *, operation: ListFailures) -> list[dict]:
    result = await operation.execute(Input(limit))
    return result.items
