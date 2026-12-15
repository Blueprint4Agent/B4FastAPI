from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import (
    BillingModule,
    HostedStatus,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    session_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedStatus


class SetupStatus(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.setup_status(data.user_id, data.session_id))
