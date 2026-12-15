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
    plan: str
    currency: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedSetup


class CreateCheckout(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.create_checkout(data.user_id, data.plan, data.currency))


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_CHECKOUT_CONFLICT",
)
@inject
async def create_checkout(
    user_id: int, plan: str, currency: str, *, operation: CreateCheckout
) -> HostedSetup:
    data = Input(user_id, plan, currency)
    output = await operation.execute(data)
    return output.result
