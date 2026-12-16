from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingCheckoutModule,
    CheckoutStatus,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    session_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: CheckoutStatus


class GetCheckoutStatus(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingCheckoutModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.checkout_status(data.user_id, data.session_id))
