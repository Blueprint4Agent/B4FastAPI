from typing import Literal

from .billing_account import BillingSetupForm, BillingSetupResponse as BillingSetupResponse


class BillingPortalForm(BillingSetupForm):
    flow: Literal["overview", "payment_method_update", "customer_update"] = "overview"
