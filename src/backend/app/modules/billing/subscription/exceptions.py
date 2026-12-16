from app.modules.billing.common.exceptions import BillingError


class ChangeConflict(BillingError):
    code = "BILLING_CHANGE_CONFLICT"
