import asyncio
from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.common.interface import AdminStatus
from app.modules.admin.status.exceptions import StatusFailed
from app.modules.admin.status.interface import StatusModule
from app.modules.billing.operations.interface import BillingOperationsModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: AdminStatus


class GetStatus(BaseUseCase[Input, Output]):
    def __init__(self, status: StatusModule, billing: BillingOperationsModule):
        self._status = status
        self._billing = billing

    @operation_failure(StatusFailed)
    async def execute(self, data: Input) -> Output:
        return Output(await self.read())

    async def read(self) -> AdminStatus:
        config = self._billing.config()
        observed, billing = await asyncio.gather(
            self._status.observe(), self._billing.health(config.enabled)
        )
        return self._status.report(observed, billing, enabled=config.enabled, live=config.livemode)
