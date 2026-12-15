from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, status
from pydantic import BaseModel, Field

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import BillingSetupForm
from app.routers.common.responses import BillingSetupResponse
from app.usecases.billing_subscription.change_subscription import (
    ChangeSubscription,
    Input as ChangeSubscriptionInput,
)
from app.usecases.billing_subscription.checkout_status import (
    GetCheckoutStatus,
    Input as GetCheckoutStatusInput,
)
from app.usecases.billing_subscription.create_checkout import (
    CreateCheckout,
    Input as CreateCheckoutInput,
)
from app.usecases.billing_subscription.subscription import (
    GetSubscription,
    Input as GetSubscriptionInput,
)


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


BILLING_ERRORS = ("BILLING_DISABLED", "BILLING_UNAVAILABLE")

router = APIRouter(dependencies=[Depends(no_store)])


@router.get(
    "/subscription",
    response_model=BillingSubscriptionResponse,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_NOT_FOUND",
        client_group="Billing",
    ),
)
@observe_service("billing.subscription")
@inject
async def subscription(current_user: CurrentUser, *, operation: GetSubscription):
    return (await operation.execute(GetSubscriptionInput(current_user.id))).result


@router.post(
    "/checkout-sessions",
    response_model=BillingSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_PLAN_UNAVAILABLE",
        "BILLING_CHECKOUT_CONFLICT",
        client_group="Billing",
    ),
)
@observe_service("billing.create_checkout")
@inject
async def create_checkout(
    form: BillingCheckoutForm, current_user: CurrentUser, *, operation: CreateCheckout
):
    return (
        await operation.execute(CreateCheckoutInput(current_user.id, form.plan, form.currency))
    ).result


@router.get(
    "/checkout-sessions/{session_id}",
    response_model=BillingCheckoutStatusResponse,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_NOT_FOUND",
        client_group="Billing",
    ),
)
@observe_service("billing.checkout_status")
@inject
async def checkout_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: CurrentUser,
    *,
    operation: GetCheckoutStatus,
):
    return (await operation.execute(GetCheckoutStatusInput(current_user.id, session_id))).result


@router.post(
    "/subscription/change",
    response_model=BillingSubscriptionResponse,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_PLAN_UNAVAILABLE",
        "BILLING_CHANGE_CONFLICT",
        "BILLING_NOT_FOUND",
        client_group="Billing",
    ),
)
@observe_service("billing.change_subscription")
@inject
async def change_subscription(
    form: BillingChangeForm, current_user: CurrentUser, *, operation: ChangeSubscription
):
    return (
        await operation.execute(
            ChangeSubscriptionInput(
                current_user.id, form.plan, form.expected_version, str(form.request_id)
            )
        )
    ).result
