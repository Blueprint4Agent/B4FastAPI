import os

from pydantic import BaseModel, ConfigDict, Field

from ...domain.inputs import BillingInputs
from .validator import INPUTS


class StripeConfig(BaseModel):
    @property
    def inputs(self) -> BillingInputs:
        return INPUTS

    @property
    def enabled(self) -> bool:
        return self.STRIPE_ENABLED

    @property
    def provider_name(self) -> str:
        return "Stripe"

    @property
    def livemode(self) -> bool:
        return self.STRIPE_SECRET_KEY.strip().startswith(("sk_live_", "rk_live_"))

    model_config = ConfigDict(hide_input_in_errors=True)
    STRIPE_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("STRIPE_ENABLED", "false").lower() == "true"
    )
    STRIPE_WEBHOOK_SECRET: str = Field(
        default_factory=lambda: os.getenv("STRIPE_WEBHOOK_SECRET", ""), repr=False, exclude=True
    )
    STRIPE_SECRET_KEY: str = Field(
        default_factory=lambda: os.getenv("STRIPE_SECRET_KEY", ""), repr=False, exclude=True
    )
    STRIPE_PUBLISHABLE_KEY: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PUBLISHABLE_KEY", "")
    )
    STRIPE_PORTAL_CONFIGURATION_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PORTAL_CONFIGURATION_ID", "")
    )
    STRIPE_MONTHLY_KRW_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_MONTHLY_KRW_PRICE_ID", "")
    )
    STRIPE_MONTHLY_USD_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_MONTHLY_USD_PRICE_ID", "")
    )
    STRIPE_ANNUAL_KRW_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_ANNUAL_KRW_PRICE_ID", "")
    )
    STRIPE_ANNUAL_USD_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_ANNUAL_USD_PRICE_ID", "")
    )
    STRIPE_PLUS_MONTHLY_KRW_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PLUS_MONTHLY_KRW_PRICE_ID", "")
    )
    STRIPE_PLUS_MONTHLY_USD_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PLUS_MONTHLY_USD_PRICE_ID", "")
    )
    STRIPE_PLUS_ANNUAL_KRW_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PLUS_ANNUAL_KRW_PRICE_ID", "")
    )
    STRIPE_PLUS_ANNUAL_USD_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PLUS_ANNUAL_USD_PRICE_ID", "")
    )
    STRIPE_PRO_MONTHLY_KRW_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PRO_MONTHLY_KRW_PRICE_ID", "")
    )
    STRIPE_PRO_MONTHLY_USD_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PRO_MONTHLY_USD_PRICE_ID", "")
    )
    STRIPE_PRO_ANNUAL_KRW_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PRO_ANNUAL_KRW_PRICE_ID", "")
    )
    STRIPE_PRO_ANNUAL_USD_PRICE_ID: str = Field(
        default_factory=lambda: os.getenv("STRIPE_PRO_ANNUAL_USD_PRICE_ID", "")
    )
    STRIPE_CHECKOUT_SUCCESS_URL: str = Field(
        default_factory=lambda: os.getenv("STRIPE_CHECKOUT_SUCCESS_URL", "")
    )
    STRIPE_CHECKOUT_CANCEL_URL: str = Field(
        default_factory=lambda: os.getenv("STRIPE_CHECKOUT_CANCEL_URL", "")
    )

    STRIPE_SETUP_SUCCESS_URL: str = Field(
        default_factory=lambda: os.getenv("STRIPE_SETUP_SUCCESS_URL", "")
    )
    STRIPE_SETUP_CANCEL_URL: str = Field(
        default_factory=lambda: os.getenv("STRIPE_SETUP_CANCEL_URL", "")
    )
