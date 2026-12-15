from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.billing.interface import BillingModule, BillingSettings


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    config: BillingSettings


class GetConfig(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(self._billing.config())


@inject
async def config(*, operation: GetConfig) -> BillingSettings:
    result = await operation.execute(Input())
    return result.config
