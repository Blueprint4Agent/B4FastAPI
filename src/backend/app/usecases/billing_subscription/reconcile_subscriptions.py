from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.billing.subscription.interface import BillingSubscriptionModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    failed_user_ids: tuple[int, ...]


class ReconcileSubscriptions(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingSubscriptionModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        failed = []
        for user_id in await self._billing.reconciliation_user_ids():
            if not await self._billing.try_sync_subscription(user_id):
                failed.append(user_id)
        return Output(tuple(failed))


@inject
async def reconcile_subscriptions(*, operation: ReconcileSubscriptions) -> tuple[int, ...]:
    result = await operation.execute(Input())
    return result.failed_user_ids
