from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.usecases.billing_invoices.invoice_detail import invoice_detail as invoice_detail_action
from app.usecases.billing_invoices.list_invoices import list_invoices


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


router = APIRouter(dependencies=[Depends(no_store)])


@router.get(
    "/invoices",
    response_model=BillingInvoicesResponse,
    responses=error_responses(list_invoices, auth="user", client_group="Billing"),
)
@observe_service("billing.invoices")
async def billing_invoices(
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 4,
    starting_after: Annotated[
        str | None, Query(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)
    ] = None,
):
    return await list_invoices(current_user.id, limit, starting_after)


@router.get(
    "/invoices/{invoice_id}",
    response_model=BillingInvoiceDetail,
    responses=error_responses(invoice_detail_action, auth="user", client_group="Billing"),
)
@observe_service("billing.invoice_detail")
async def invoice_detail(
    invoice_id: Annotated[str, Path(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)],
    current_user: CurrentUser,
):
    return await invoice_detail_action(current_user.id, invoice_id)
