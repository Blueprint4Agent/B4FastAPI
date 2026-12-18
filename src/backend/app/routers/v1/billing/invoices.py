from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.billing import InvoiceCursor, InvoiceId
from app.http.dependencies.cache import no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import ResponseModel
from app.usecases.billing_invoices.invoice_detail import (
    GetInvoiceDetail,
    Input as GetInvoiceDetailInput,
)
from app.usecases.billing_invoices.list_invoices import Input as ListInvoicesInput, ListInvoices


class BillingInvoiceResponse(ResponseModel):
    id: str
    number: str | None = None
    created: int
    status: str
    amount: int
    currency: str
    url: str | None = None


class BillingInvoiceLine(ResponseModel):
    description: str
    amount: int
    quantity: int | None = None


class BillingInvoiceDetail(BillingInvoiceResponse):
    subtotal: int
    total: int
    amount_paid: int
    amount_due: int
    pdf_url: str | None = None
    lines: list[BillingInvoiceLine]
    lines_has_more: bool = False


class BillingInvoicesResponse(ResponseModel):
    items: list[BillingInvoiceResponse]
    has_more: bool
    next_cursor: str | None = None


INVOICE_ERRORS = ("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")

router = APIRouter(dependencies=[Depends(no_store)])


@router.get(
    "/invoices",
    response_model=BillingInvoicesResponse,
    responses=error_responses(
        *INVOICE_ERRORS,
    ),
)
@inject
async def billing_invoices(
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 4,
    starting_after: InvoiceCursor = None,
    *,
    operation: ListInvoices,
) -> BillingInvoicesResponse:
    output = await operation.execute(ListInvoicesInput(current_user.id, limit, starting_after))
    return BillingInvoicesResponse.model_validate(output.result)


@router.get(
    "/invoices/{invoice_id}",
    response_model=BillingInvoiceDetail,
    responses=error_responses(
        *INVOICE_ERRORS,
    ),
)
@inject
async def invoice_detail(
    invoice_id: InvoiceId,
    current_user: CurrentUser,
    *,
    operation: GetInvoiceDetail,
) -> BillingInvoiceDetail:
    output = await operation.execute(GetInvoiceDetailInput(current_user.id, invoice_id))
    return BillingInvoiceDetail.model_validate(output.result)
