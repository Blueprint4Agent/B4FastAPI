from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.admin.exceptions import DemoFailed
from app.modules.admin.interface import AdminModule

from .status import _read_status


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


@errors("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")
@operation_failure(DemoFailed)
@inject
async def demo_status(*, operation: GetDemoStatus) -> dict:
    output = await operation.execute(Input(_read_status))
    return output.result
