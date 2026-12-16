from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.account.interface import BillingAccountModule
from app.modules.billing.common.interface import HostedSetup


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedSetup


class CreateSetup(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingAccountModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.create_setup(data.user_id, data.request_id))
