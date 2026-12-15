from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.admin.exceptions import StatusFailed
from app.modules.admin.interface import AdminModule
from app.modules.billing.interface import BillingModule
from app.usecases.integration_health.check_billing_connection import check_billing_connection


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    probe: Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class GetStatus(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule, billing: BillingModule):
        self._admin = admin
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        config = self._billing.config()
        return Output(
            await self._admin.status(
                enabled=config.enabled, live=config.livemode, billing_probe=data.probe
            )
        )


@inject
async def _read_status(*, operation: GetStatus) -> dict:
    result = await operation.execute(Input(check_billing_connection))
    return result.result


@errors("INSUFFICIENT_ROLE", "ADMIN_STATUS_FAILED")
@operation_failure(StatusFailed)
async def status() -> dict:
    return await _read_status()
