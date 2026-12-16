from app.common.exceptions import InvalidField
from app.modules.billing.common.exceptions import BillingError


class PaymentMethodRequired(BillingError):
    code = "BILLING_METHOD_REQUIRED"


class InvalidAddress(InvalidField):
    field = "address"

    def __init__(self, component: str, message: str):
        super().__init__(message)
        self.path = (component,) if component else ()
