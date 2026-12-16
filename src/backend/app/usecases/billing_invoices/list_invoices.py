from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.invoice.interface import BillingInvoiceModule, InvoicePage


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    limit: int
    starting_after: str | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: InvoicePage


class ListInvoices(BaseUseCase[Input, Output]):
    def __init__(self, billing: BillingInvoiceModule):
        self._billing = billing

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._billing.list_invoices(data.user_id, data.limit, data.starting_after)
        )
