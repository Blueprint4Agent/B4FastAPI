from app.common.exceptions import DomainError
from app.modules.billing.common.exceptions import BillingError


class BillingReviewRequired(DomainError):
    code = "ACCOUNT_BILLING_REVIEW_REQUIRED"


class CheckoutConflict(BillingError):
    code = "BILLING_CHECKOUT_CONFLICT"
