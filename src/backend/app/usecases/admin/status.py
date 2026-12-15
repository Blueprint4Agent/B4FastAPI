from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.admin.exceptions import StatusFailed
from app.modules.admin.interface import AdminModule
from app.modules.billing.interface import BillingModule
from app.usecases.health.check_billing_connection import check_billing_connection


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


@errors("INSUFFICIENT_ROLE", "ADMIN_STATUS_FAILED")
class GetStatus(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule, billing: BillingModule):
        self._admin = admin
        self._billing = billing

    @operation_failure(StatusFailed)
    async def execute(self, data: Input) -> Output:
        return Output(await self.read())

    async def read(self) -> dict:
        config = self._billing.config()
        return await self._admin.status(
            enabled=config.enabled, live=config.livemode, billing_probe=check_billing_connection
        )
