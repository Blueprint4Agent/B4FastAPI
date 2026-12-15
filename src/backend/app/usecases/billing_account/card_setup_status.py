from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import (
    BillingModule,
    CardStatus,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    intent_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: CardStatus


class CardSetupStatus(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.card_setup_status(data.user_id, data.intent_id))


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
@inject
async def card_setup_status(
    user_id: int, intent_id: str, *, operation: CardSetupStatus
) -> CardStatus:
    data = Input(user_id, intent_id)
    output = await operation.execute(data)
    return output.result
