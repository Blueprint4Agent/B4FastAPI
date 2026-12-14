from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BillingSetupForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID = Field(description="Reuse this UUID when retrying the same setup request.")


class BillingSetupResponse(BaseModel):
    id: str
    url: str


class BillingSetupStatusResponse(BaseModel):
    id: str
    status: Literal["open", "complete", "expired"]
    registered: bool


class BillingPaymentMethodResponse(BaseModel):
    id: str
    type: Literal["card", "link"]
    brand: str | None = None
    last4: str | None = None
    exp_month: int | None = None
    exp_year: int | None = None


class BillingPaymentMethodsResponse(BaseModel):
    items: list[BillingPaymentMethodResponse]
    has_more: bool
    next_cursor: str | None = None


class BillingAddress(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    country: str = Field(default="", pattern=r"^([A-Z]{2})?$", max_length=2)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    line1: str = Field(default="", max_length=200)
    line2: str = Field(default="", max_length=200)
    postal_code: str = Field(default="", max_length=20)


class BillingProfileForm(BillingSetupForm):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=255)
    name: str = Field(min_length=1, max_length=150)
    address: BillingAddress


class BillingMethodForm(BillingSetupForm):
    action: Literal["default", "remove"]


class BillingCardSetupResponse(BaseModel):
    id: str
    client_secret: str


class BillingCardSetupStatus(BaseModel):
    registered: bool


class BillingProfileResponse(BaseModel):
    email: str | None = None
    name: str | None = None
    address: list[str] = Field(default_factory=list)
    address_fields: BillingAddress = Field(default_factory=BillingAddress)
    default_payment_method: str | None = None
    portal_enabled: bool = False
