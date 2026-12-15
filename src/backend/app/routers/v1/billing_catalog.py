from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from app.http.dependencies.authentication import CurrentUser
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.usecases.billing_catalog.config import config
from app.usecases.billing_catalog.plans import plans as plans_action


class BillingConfigResponse(BaseModel):
    enabled: bool
    livemode: bool
    publishable_key: str | None = None


class BillingPriceResponse(BaseModel):
    plan: Literal["monthly", "annual", "pro_monthly", "pro_annual"]
    currency: Literal["krw", "usd"]
    amount: int = Field(ge=0, description="Minor currency units; KRW has no decimal places.")


class BillingPlansResponse(BaseModel):
    enabled: bool
    livemode: bool
    prices: list[BillingPriceResponse]


router = APIRouter()


@router.get(
    "/config",
    response_model=BillingConfigResponse,
    responses=error_responses(auth="user", client_group="Billing"),
)
async def billing_config(response: Response, current_user: CurrentUser):
    response.headers["Cache-Control"] = "no-store"
    return await config()


@router.get(
    "/plans",
    response_model=BillingPlansResponse,
    responses=error_responses(plans_action, auth="user", client_group="Billing"),
)
@observe_service("billing.plans")
async def plans(response: Response, current_user: CurrentUser):
    response.headers["Cache-Control"] = "no-store"
    return await plans_action()
