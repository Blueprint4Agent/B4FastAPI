from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.billing.catalog.interface import BillingCatalogModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class CheckBillingConnection(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingCatalogModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        await self._billing.check_connection()
        return Output()


@inject
async def check_billing_connection(*, operation: CheckBillingConnection) -> None:
    await operation.execute(Input())
