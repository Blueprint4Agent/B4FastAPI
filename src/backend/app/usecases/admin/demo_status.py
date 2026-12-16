from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.common.interface import AdminStatus
from app.modules.admin.demo.exceptions import DemoFailed
from app.modules.admin.demo.interface import DemoModule

from .status import GetStatus


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: AdminStatus


class GetDemoStatus(BaseUseCase[Input, Output]):
    def __init__(self, demo: DemoModule, status: GetStatus):
        self._demo = demo
        self._status = status

    @operation_failure(DemoFailed)
    async def execute(self, data: Input) -> Output:
        return Output(await self._demo.demo_status(self._status.read))
