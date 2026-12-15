from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import BillingModule, HostedSetup


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    flow: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedSetup


class CreatePortalSession(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.create_portal_session(data.user_id, data.request_id, data.flow)
        )


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
)
@inject
async def create_portal_session(
    user_id: int, request_id: str, flow: str, *, operation: CreatePortalSession
) -> HostedSetup:
    data = Input(user_id, request_id, flow)
    output = await operation.execute(data)
    return output.result
