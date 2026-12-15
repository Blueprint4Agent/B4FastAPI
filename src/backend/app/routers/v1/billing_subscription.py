from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Response, status
from pydantic import BaseModel, Field

from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.billing import BillingSetupForm, BillingSetupResponse as BillingSetupResponse
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.billing_subscription.change_subscription import (
    change_subscription as change_subscription_action,
)
from app.usecases.billing_subscription.checkout_status import (
    checkout_status as checkout_status_action,
)
from app.usecases.billing_subscription.create_checkout import (
    create_checkout as create_checkout_action,
)
from app.usecases.billing_subscription.subscription import subscription as subscription_action


class BillingCheckoutForm(BillingSetupForm):
    plan: Literal["monthly", "annual", "pro_monthly", "pro_annual"]
    currency: Literal["krw", "usd"]


class BillingSubscriptionResponse(BaseModel):
    plan: Literal["free", "monthly", "annual", "pro_monthly", "pro_annual", "unknown"]
    status: str
    currency: str | None = None
    current_period_end: int | None = None
    cancel_at_period_end: bool = False
    has_subscription: bool = False
    can_manage: bool = False
    payment_required: bool = False
    payment_url: str | None = None
    change_version: str | None = None
    pending_plan: Literal["free", "monthly", "annual", "pro_monthly", "pro_annual"] | None = None
    pending_effective_at: int | None = None


class BillingCheckoutStatusResponse(BaseModel):
    id: str
    status: Literal["open", "complete", "expired"]
    paid: bool


class BillingChangeForm(BillingSetupForm):
    plan: Literal["free", "monthly", "annual", "pro_monthly", "pro_annual", "keep"]
    expected_version: str = Field(pattern=r"^[a-f0-9]{64}$")


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(dependencies=[Depends(no_store)])


@router.get(
    "/subscription",
    response_model=BillingSubscriptionResponse,
    responses=error_responses(subscription_action, auth="user", client_group="Billing"),
)
@observe_service("billing.subscription")
async def subscription(
    current_user: UserResponse = Depends(get_current_user),
):
    return await subscription_action(current_user.id)


@router.post(
    "/checkout-sessions",
    response_model=BillingSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(create_checkout_action, auth="user", client_group="Billing"),
)
@observe_service("billing.create_checkout")
async def create_checkout(
    form: BillingCheckoutForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await create_checkout_action(current_user.id, form.plan, form.currency)


@router.get(
    "/checkout-sessions/{session_id}",
    response_model=BillingCheckoutStatusResponse,
    responses=error_responses(checkout_status_action, auth="user", client_group="Billing"),
)
@observe_service("billing.checkout_status")
async def checkout_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
):
    return await checkout_status_action(current_user.id, session_id)


@router.post(
    "/subscription/change",
    response_model=BillingSubscriptionResponse,
    responses=error_responses(change_subscription_action, auth="user", client_group="Billing"),
)
@observe_service("billing.change_subscription")
async def change_subscription(
    form: BillingChangeForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await change_subscription_action(
        current_user.id, form.plan, form.expected_version, str(form.request_id)
    )
