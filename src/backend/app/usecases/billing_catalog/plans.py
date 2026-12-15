from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import BillingModule, PlanCatalog


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    plans: PlanCatalog


class ListPlans(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.plans())


@errors("BILLING_UNAVAILABLE", "BILLING_PLAN_UNAVAILABLE")
@inject
async def plans(*, operation: ListPlans) -> PlanCatalog:
    result = await operation.execute(Input())
    return result.plans
