from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.billing_invoices.invoice_detail import (
    GetInvoiceDetail,
    Input as GetInvoiceDetailInput,
)
from app.usecases.billing_invoices.list_invoices import Input as ListInvoicesInput, ListInvoices


class BillingInvoiceResponse(BaseModel):
    id: str
    number: str | None = None
    created: int
    status: str
    amount: int
    currency: str
    url: str | None = None


class BillingInvoiceLine(BaseModel):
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


class BillingInvoicesResponse(BaseModel):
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
        client_group="Billing",
    ),
)
@observe_service("billing.invoices")
@inject
async def billing_invoices(
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 4,
    starting_after: Annotated[
        str | None, Query(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)
    ] = None,
    *,
    operation: ListInvoices,
):
    return (
        await operation.execute(ListInvoicesInput(current_user.id, limit, starting_after))
    ).result


@router.get(
    "/invoices/{invoice_id}",
    response_model=BillingInvoiceDetail,
    responses=error_responses(
        *INVOICE_ERRORS,
        client_group="Billing",
    ),
)
@observe_service("billing.invoice_detail")
@inject
async def invoice_detail(
    invoice_id: Annotated[str, Path(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)],
    current_user: CurrentUser,
    *,
    operation: GetInvoiceDetail,
):
    return (await operation.execute(GetInvoiceDetailInput(current_user.id, invoice_id))).result
