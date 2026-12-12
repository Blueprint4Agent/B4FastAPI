from app.common.exceptions import DomainError


class BillingReviewRequired(DomainError):
    code = "ACCOUNT_BILLING_REVIEW_REQUIRED"
