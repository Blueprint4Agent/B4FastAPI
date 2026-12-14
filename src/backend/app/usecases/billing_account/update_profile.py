from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import BillingModule, Profile


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    email: str
    name: str
    address: dict[str, str]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: Profile


class UpdateProfile(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.update_profile(
                data.user_id, data.request_id, data.email, data.name, data.address
            )
        )
