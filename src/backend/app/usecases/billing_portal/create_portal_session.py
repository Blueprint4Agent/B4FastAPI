from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.common.interface import HostedSetup
from app.modules.billing.portal.interface import BillingPortalModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    flow: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: HostedSetup


class CreatePortalSession(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingPortalModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.create_portal_session(data.user_id, data.request_id, data.flow)
        )
