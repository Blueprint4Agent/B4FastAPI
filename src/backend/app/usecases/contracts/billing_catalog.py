from typing import Literal

from pydantic import BaseModel, Field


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
