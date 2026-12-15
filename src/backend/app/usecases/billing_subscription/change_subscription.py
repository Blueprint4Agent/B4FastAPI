from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import (
    BillingModule,
    SubscriptionInfo,
)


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
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.change_subscription(
                data.user_id, data.plan, data.expected_version, data.request_id
            )
        )


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_CHANGE_CONFLICT",
    "BILLING_NOT_FOUND",
)
@inject
async def change_subscription(
    user_id: int,
    plan: str,
    expected_version: str,
    request_id: str,
    *,
    operation: ChangeSubscription,
) -> SubscriptionInfo:
    data = Input(user_id, plan, expected_version, request_id)
    output = await operation.execute(data)
    return output.result
