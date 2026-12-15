from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import (
    BillingModule,
    HostedSetup,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedSetup


class CreateSetup(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.create_setup(data.user_id, data.request_id))


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_RECONCILIATION_REQUIRED")
@inject
async def create_setup(user_id: int, request_id: str, *, operation: CreateSetup) -> HostedSetup:
    data = Input(user_id, request_id)
    output = await operation.execute(data)
    return output.result
