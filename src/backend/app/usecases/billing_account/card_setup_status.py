from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingAccountModule,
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
    def __init__(self, billing: BillingAccountModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.card_setup_status(data.user_id, data.intent_id))
