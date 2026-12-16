from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingAccountModule,
    MethodPage,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    method_type: str
    limit: int
    starting_after: str | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: MethodPage


class ListPaymentMethods(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingAccountModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.list_payment_methods(
                data.user_id, data.method_type, data.limit, data.starting_after
            )
        )
