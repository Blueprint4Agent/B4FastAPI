from app.modules.billing.common.exceptions import BillingError


class WebhookInvalid(BillingError):
    code = "BILLING_WEBHOOK_INVALID"


class WebhookUnavailable(BillingError):
    code = "BILLING_WEBHOOK_UNAVAILABLE"
