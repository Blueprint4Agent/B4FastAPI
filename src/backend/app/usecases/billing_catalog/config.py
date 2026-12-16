from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.catalog.interface import BillingCatalogModule
from app.modules.billing.common.interface import BillingSettings


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    config: BillingSettings


class GetConfig(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingCatalogModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(self._billing.config())
