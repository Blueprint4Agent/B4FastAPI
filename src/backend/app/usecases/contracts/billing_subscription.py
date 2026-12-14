from typing import Literal

from pydantic import BaseModel, Field

from .billing_account import BillingSetupForm, BillingSetupResponse as BillingSetupResponse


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
