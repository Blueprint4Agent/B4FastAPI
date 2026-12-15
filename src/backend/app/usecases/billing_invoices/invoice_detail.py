from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.billing.interface import BillingModule, InvoiceDetail


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    invoice_id: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: InvoiceDetail


class GetInvoiceDetail(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(await self._billing.invoice_detail(data.user_id, data.invoice_id))


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
@inject
async def invoice_detail(
    user_id: int, invoice_id: str, *, operation: GetInvoiceDetail
) -> InvoiceDetail:
    data = Input(user_id, invoice_id)
    output = await operation.execute(data)
    return output.result
