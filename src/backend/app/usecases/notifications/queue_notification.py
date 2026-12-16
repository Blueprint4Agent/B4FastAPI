from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.notification.outbox.interface import NotificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    key: str
    kind: str
    email: str = field(repr=False)
    name: str = field(default="", repr=False)
    language: str = "en"
    plan: str = ""
    previous_key: str | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class QueueNotification(BaseUseCase[Input, Output]):
    def __init__(self, notification: NotificationModule):
        self._notification = notification

    async def execute(self, data: Input) -> Output:
        queued = await self._notification.enqueue(
            data.key,
            data.kind,
            email=data.email,
            name=data.name,
            language=data.language,
            plan=data.plan,
            previous_key=data.previous_key,
        )
        if queued:
            await self._notification.wake_delivery()
        return Output()


@inject
async def queue_notification(
    key: str,
    kind: str,
    *,
    email: str,
    name: str = "",
    language: str = "en",
    plan: str = "",
    previous_key: str | None = None,
    operation: QueueNotification,
) -> None:
    data = Input(
        key, kind, email=email, name=name, language=language, plan=plan, previous_key=previous_key
    )
    await operation.execute(data)
