from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.checkout.interface import BillingCheckoutModule, CheckoutStatus
from app.modules.billing.subscription.interface import BillingSubscriptionModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    session_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: CheckoutStatus


class GetCheckoutStatus(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingCheckoutModule, subscriptions: BillingSubscriptionModule):
        self._billing = billing
        self._subscriptions = subscriptions

    async def execute(self, data: Input) -> Output:
        status = await self._billing.checkout_status(data.user_id, data.session_id)
        if status.requires_sync:
            await self._subscriptions.sync_subscription(data.user_id)
        return Output(status)
