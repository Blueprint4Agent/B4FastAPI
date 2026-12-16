from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.notification.inbox.interface import InboxModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    key: str
    kind: str
    title: str
    body: str
    action_path: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    created: bool


class Deliver(BaseUseCase[Input, Output]):
    def __init__(self, inbox: InboxModule):
        self._inbox = inbox

    async def execute(self, data: Input) -> Output:
        created = await self._inbox.deliver(
            key=data.key,
            user_id=data.user_id,
            kind=data.kind,
            title=data.title,
            body=data.body,
            action_path=data.action_path,
        )
        if created:
            await self._inbox.changed(data.user_id)
        return Output(created)


@inject
async def deliver(
    *,
    key: str,
    user_id: int,
    kind: str,
    title: str,
    body: str,
    action_path: str,
    operation: Deliver,
) -> bool:
    result = await operation.execute(Input(user_id, key, kind, title, body, action_path))
    return result.created
