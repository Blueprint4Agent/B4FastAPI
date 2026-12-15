from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.admin.exceptions import DemoFailed
from app.modules.admin.interface import AdminModule

from .status import GetStatus


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


@errors("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")
class GetDemoStatus(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule, status: GetStatus):
        self._admin = admin
        self._status = status

    @operation_failure(DemoFailed)
    async def execute(self, data: Input) -> Output:
        return Output(await self._admin.demo_status(self._status.read))
