from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingAccountModule,
    CardSetup,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: CardSetup


class CreateCardSetup(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingAccountModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.create_card_setup(data.user_id, data.request_id))
