from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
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


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
@inject
async def setup_status(user_id: int, session_id: str, *, operation: SetupStatus) -> HostedStatus:
    data = Input(user_id, session_id)
    output = await operation.execute(data)
    return output.result
