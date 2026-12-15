from dataclasses import dataclass

from app.common.domain.email import Email
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.billing.interface import BillingModule, Profile


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    request_id: str
    email: Email
    name: str
    address: dict[str, str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "email", Email.parse(self.email))


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: Profile


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
class UpdateProfile(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.update_profile(
                data.user_id, data.request_id, data.email, data.name, data.address
            )
        )
