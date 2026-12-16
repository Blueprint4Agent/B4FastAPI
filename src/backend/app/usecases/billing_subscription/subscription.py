from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingSubscriptionModule,
    SubscriptionInfo,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: SubscriptionInfo


class GetSubscription(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingSubscriptionModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.subscription(data.user_id))
