from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.error.billing_exception import billing_error_responses
from app.core.error.response_contracts import current_user_error_responses
from app.deps import get_current_user
from app.models.billing import (
    BillingChangeForm,
    BillingCheckoutForm,
    BillingCheckoutStatusResponse,
    BillingInvoiceDetail,
    BillingInvoicesResponse,
    BillingPortalForm,
    BillingSubscriptionResponse,
)
from app.services.billing import BillingService
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.billing_account import BillingSetupResponse


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    dependencies=[Depends(no_store)],
    responses=current_user_error_responses(
        billing_error_responses(),
    ),
)


@router.get("/subscription", response_model=BillingSubscriptionResponse)
async def subscription(
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingSubscriptionResponse:
    return await service.subscription(current_user.id)


@router.post(
    "/checkout-sessions", response_model=BillingSetupResponse, status_code=status.HTTP_201_CREATED
)
async def create_checkout(
    form: BillingCheckoutForm,
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingSetupResponse:
    return await service.create_checkout(current_user.id, form)


@router.get("/checkout-sessions/{session_id}", response_model=BillingCheckoutStatusResponse)
async def checkout_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingCheckoutStatusResponse:
    return await service.checkout_status(current_user.id, session_id)


@router.post("/subscription/change", response_model=BillingSubscriptionResponse)
async def change_subscription(
    form: BillingChangeForm,
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingSubscriptionResponse:
    return await service.change_subscription(current_user.id, form)


@router.get("/invoices", response_model=BillingInvoicesResponse)
async def billing_invoices(
    limit: Annotated[int, Query(ge=1, le=100)] = 4,
    starting_after: Annotated[
        str | None, Query(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)
    ] = None,
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingInvoicesResponse:
    return await service.invoices(current_user.id, limit, starting_after)


@router.get("/invoices/{invoice_id}", response_model=BillingInvoiceDetail)
async def invoice_detail(
    invoice_id: Annotated[str, Path(pattern=r"^in_[A-Za-z0-9]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingInvoiceDetail:
    return await service.invoice_detail(current_user.id, invoice_id)


@router.post(
    "/portal-sessions", response_model=BillingSetupResponse, status_code=status.HTTP_201_CREATED
)
async def billing_portal(
    form: BillingPortalForm,
    current_user: UserResponse = Depends(get_current_user),
    service: BillingService = Depends(BillingService),
) -> BillingSetupResponse:
    return await service.portal(current_user.id, form)
