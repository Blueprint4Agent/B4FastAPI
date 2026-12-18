from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.billing_catalog.config import GetConfig, Input as GetConfigInput
from app.usecases.billing_catalog.plans import Input as ListPlansInput, ListPlans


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


router = APIRouter(dependencies=[Depends(no_store)])


@router.get(
    "/config",
    response_model=BillingConfigResponse,
)
@inject
async def billing_config(current_user: CurrentUser, *, operation: GetConfig):
    return (await operation.execute(GetConfigInput())).config


@router.get(
    "/plans",
    response_model=BillingPlansResponse,
    responses=error_responses("BILLING_UNAVAILABLE", "BILLING_PLAN_UNAVAILABLE"),
)
@inject
async def plans(current_user: CurrentUser, *, operation: ListPlans):
    return (await operation.execute(ListPlansInput())).plans
