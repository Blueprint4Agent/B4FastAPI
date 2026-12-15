from dataclasses import dataclass

from app.common.domain.email import Email
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import BillingModule, Profile


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    email: Email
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


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
@inject
async def update_profile(
    user_id: int,
    request_id: str,
    email: Email | str,
    name: str,
    address: dict[str, str],
    *,
    operation: UpdateProfile,
) -> Profile:
    data = Input(user_id, request_id, Email.parse(email), name, address)
    output = await operation.execute(data)
    return output.result
