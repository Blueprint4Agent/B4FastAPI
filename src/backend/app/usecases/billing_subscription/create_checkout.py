from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingCheckoutModule,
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
    def __init__(self, billing: BillingCheckoutModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.create_checkout(data.user_id, data.plan, data.currency))
