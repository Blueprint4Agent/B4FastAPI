from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.exceptions import StatusFailed
from app.modules.admin.interface import AdminModule, AdminStatus
from app.modules.billing.catalog.interface import BillingCatalogModule
from app.usecases.health.check_billing_connection import check_billing_connection


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: AdminStatus


class GetStatus(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule, billing: BillingCatalogModule):
        self._admin = admin
        self._billing = billing

    @operation_failure(StatusFailed)
    async def execute(self, data: Input) -> Output:
        return Output(await self.read())

    async def read(self) -> AdminStatus:
        config = self._billing.config()
        return await self._admin.status(
            enabled=config.enabled, live=config.livemode, billing_probe=check_billing_connection
        )
