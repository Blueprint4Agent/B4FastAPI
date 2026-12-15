from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.billing.interface import (
    BillingModule,
    Profile,
)


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    method_id: str
    request_id: str
    action: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: Profile


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_NOT_FOUND",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_METHOD_REQUIRED",
)
class ManageMethod(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.manage_method(
                data.user_id, data.method_id, data.request_id, data.action
            )
        )
