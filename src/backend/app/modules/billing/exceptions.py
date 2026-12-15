from app.common.exceptions import DomainError, InvalidField


class BillingReviewRequired(DomainError):
    code = "ACCOUNT_BILLING_REVIEW_REQUIRED"


class BillingError(DomainError):
    pass


class PlanUnavailable(BillingError):
    code = "BILLING_PLAN_UNAVAILABLE"


class ProviderUnavailable(BillingError):
    code = "BILLING_UNAVAILABLE"


class AuthenticationRejected(ProviderUnavailable):
    pass


class PermissionDenied(ProviderUnavailable):
    pass


class SessionNotFound(BillingError):
    code = "BILLING_NOT_FOUND"


class BillingDisabled(BillingError):
    code = "BILLING_DISABLED"


class ReconciliationRequired(BillingError):
    code = "BILLING_RECONCILIATION_REQUIRED"


class PaymentMethodRequired(BillingError):
    code = "BILLING_METHOD_REQUIRED"


class CheckoutConflict(BillingError):
    code = "BILLING_CHECKOUT_CONFLICT"


class ChangeConflict(BillingError):
    code = "BILLING_CHANGE_CONFLICT"


class WebhookInvalid(BillingError):
    code = "BILLING_WEBHOOK_INVALID"


class WebhookUnavailable(BillingError):
    code = "BILLING_WEBHOOK_UNAVAILABLE"


class InvalidAddress(InvalidField):
    field = "address"

    def __init__(self, component: str, message: str):
        super().__init__(message)
        self.path = (component,) if component else ()
