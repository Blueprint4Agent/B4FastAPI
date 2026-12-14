from app.bindings.billing import billing
from app.common.usecase import errors
from app.usecases.contracts.billing_invoices import BillingInvoiceDetail, BillingInvoicesResponse

from .invoice_detail import GetInvoiceDetail, Input as GetInvoiceDetailInput
from .list_invoices import Input as ListInvoicesInput, ListInvoices


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
async def list_invoices(
    user_id: int, limit: int, starting_after: str | None
) -> BillingInvoicesResponse:
    data = ListInvoicesInput(user_id, limit, starting_after)
    output = await ListInvoices(billing).execute(data)
    return BillingInvoicesResponse.model_validate(output.result, from_attributes=True)


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
async def invoice_detail(user_id: int, invoice_id: str) -> BillingInvoiceDetail:
    data = GetInvoiceDetailInput(user_id, invoice_id)
    output = await GetInvoiceDetail(billing).execute(data)
    return BillingInvoiceDetail.model_validate(output.result, from_attributes=True)
