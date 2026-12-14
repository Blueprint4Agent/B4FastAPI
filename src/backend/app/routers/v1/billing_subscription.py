from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response, status

from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import billing_subscription
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.billing_subscription import (
    BillingChangeForm,
    BillingCheckoutForm,
    BillingCheckoutStatusResponse,
    BillingSetupResponse,
    BillingSubscriptionResponse,
)


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(route_class=AccountRoute, dependencies=[Depends(no_store)])


@router.get("/subscription", response_model=BillingSubscriptionResponse)
@errors_from(billing_subscription.subscription)
@observe_service("billing.subscription")
async def subscription(
    current_user: UserResponse = Depends(get_current_user),
) -> BillingSubscriptionResponse:
    return await billing_subscription.subscription(current_user.id)


@router.post(
    "/checkout-sessions", response_model=BillingSetupResponse, status_code=status.HTTP_201_CREATED
)
@errors_from(billing_subscription.create_checkout)
@observe_service("billing.create_checkout")
async def create_checkout(
    form: BillingCheckoutForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingSetupResponse:
    return await billing_subscription.create_checkout(current_user.id, form)


@router.get("/checkout-sessions/{session_id}", response_model=BillingCheckoutStatusResponse)
@errors_from(billing_subscription.checkout_status)
@observe_service("billing.checkout_status")
async def checkout_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
) -> BillingCheckoutStatusResponse:
    return await billing_subscription.checkout_status(current_user.id, session_id)


@router.post("/subscription/change", response_model=BillingSubscriptionResponse)
@errors_from(billing_subscription.change_subscription)
@observe_service("billing.change_subscription")
async def change_subscription(
    form: BillingChangeForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingSubscriptionResponse:
    return await billing_subscription.change_subscription(current_user.id, form)
