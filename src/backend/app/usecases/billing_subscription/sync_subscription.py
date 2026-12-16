from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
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


class SyncSubscription(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingSubscriptionModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.sync_subscription(data.user_id))


@inject
async def sync_subscription(user_id: int, *, operation: SyncSubscription) -> SubscriptionInfo:
    data = Input(user_id)
    output = await operation.execute(data)
    return output.result
