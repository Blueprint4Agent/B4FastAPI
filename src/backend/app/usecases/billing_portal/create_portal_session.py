from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.billing.interface import BillingModule, HostedSetup


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    flow: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedSetup


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
)
class CreatePortalSession(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.create_portal_session(data.user_id, data.request_id, data.flow)
        )
