from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.billing.catalog.interface import BillingCatalogModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    enabled: bool


class InitializeBilling(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingCatalogModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.initialize())


@inject
async def initialize_billing(*, operation: InitializeBilling) -> bool:
    result = await operation.execute(Input())
    return result.enabled
