from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import (
    BillingModule,
    Profile,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: Profile


class GetProfile(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.profile(data.user_id))


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_RECONCILIATION_REQUIRED")
@inject
async def profile(user_id: int, *, operation: GetProfile) -> Profile:
    data = Input(user_id)
    output = await operation.execute(data)
    return output.result
