from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response

from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import billing_invoices as invoices
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.billing_invoices import BillingInvoiceDetail, BillingInvoicesResponse


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(route_class=AccountRoute, dependencies=[Depends(no_store)])


@router.get("/invoices", response_model=BillingInvoicesResponse)
@errors_from(invoices.list_invoices)
@observe_service("billing.invoices")
async def billing_invoices(
    limit: Annotated[int, Query(ge=1, le=100)] = 4,
    starting_after: Annotated[
        str | None, Query(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)
    ] = None,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingInvoicesResponse:
    return await invoices.list_invoices(current_user.id, limit, starting_after)


@router.get("/invoices/{invoice_id}", response_model=BillingInvoiceDetail)
@errors_from(invoices.invoice_detail)
@observe_service("billing.invoice_detail")
async def invoice_detail(
    invoice_id: Annotated[str, Path(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
) -> BillingInvoiceDetail:
    return await invoices.invoice_detail(current_user.id, invoice_id)
