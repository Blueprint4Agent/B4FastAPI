from app.common.exceptions import DomainError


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
