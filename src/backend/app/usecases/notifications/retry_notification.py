from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.notification.outbox.interface import NotificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    key: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    queued: bool


class RetryNotification(BaseUseCase[Input, Output]):
    def __init__(self, notification: NotificationModule):
        self._notification = notification

    async def execute(self, data: Input) -> Output:
        return Output(await self._notification.retry(data.key))


@inject
async def retry_notification(key: str, *, operation: RetryNotification) -> bool:
    result = await operation.execute(Input(key))
    return result.queued
