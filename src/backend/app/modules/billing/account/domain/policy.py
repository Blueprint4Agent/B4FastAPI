from app.modules.billing.account.exceptions import PaymentMethodRequired
from app.modules.billing.common.domain.entity import PaymentRecord
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.exceptions import ReconciliationRequired, SessionNotFound


class AccountPolicy:
    @staticmethod
    def hosted_registration(
        session: PaymentRecord, user_id: int, customer_id: str, livemode: bool
    ) -> bool:
        BillingPolicy.check_owner(session, customer_id, livemode)
        if session.mode != "setup" or session.client_reference_id != str(user_id):
            raise SessionNotFound()
        intent = session.setup_intent
        return bool(
            session.status == "complete"
            and intent
            and not isinstance(intent, str)
            and intent.status == "succeeded"
            and intent.customer == customer_id
            and getattr(intent, "livemode", None) == livemode
            and intent.payment_method
        )

    @staticmethod
    def default_method(customer: PaymentRecord, subscriptions: list[PaymentRecord]) -> str | None:
        default = getattr(customer.invoice_settings, "default_payment_method", None)
        if len(subscriptions) == 1:
            default = getattr(subscriptions[0], "default_payment_method", None) or default
        return default if isinstance(default, str) else getattr(default, "id", None)

    @classmethod
    def check_method_change(
        cls,
        customer: PaymentRecord,
        subscriptions: list[PaymentRecord],
        method: PaymentRecord,
        method_id: str,
        action: str,
    ) -> None:
        if len(subscriptions) > 1 or getattr(customer, "deleted", False):
            raise ReconciliationRequired()
        if action == "remove":
            default = cls.default_method(customer, subscriptions)
            if subscriptions and (not default or default == method_id):
                raise PaymentMethodRequired()
        elif action != "default" or method.type not in ("card", "link"):
            raise SessionNotFound()
