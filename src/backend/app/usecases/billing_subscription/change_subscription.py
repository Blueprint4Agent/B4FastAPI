from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.subscription.interface import BillingSubscriptionModule, SubscriptionInfo


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    plan: str
    expected_version: str
    request_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: SubscriptionInfo


class ChangeSubscription(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingSubscriptionModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.change_subscription(
                data.user_id, data.plan, data.expected_version, data.request_id
            )
        )
