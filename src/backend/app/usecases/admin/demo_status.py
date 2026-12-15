from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.interface import AdminModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    load: Callable[[], Awaitable[dict]]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class GetDemoStatus(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule):
        self._admin = admin

    async def execute(self, data: Input) -> Output:
        return Output(await self._admin.demo_status(data.load))
