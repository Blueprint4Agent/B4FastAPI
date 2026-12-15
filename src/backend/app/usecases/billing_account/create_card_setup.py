from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.billing.interface import (
    BillingModule,
    CardSetup,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: CardSetup


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_PLAN_UNAVAILABLE",
)
class CreateCardSetup(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.create_card_setup(data.user_id, data.request_id))
