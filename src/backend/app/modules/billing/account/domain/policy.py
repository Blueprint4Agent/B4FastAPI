from app.modules.billing.account.exceptions import PaymentMethodRequired
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.domain.records import (
    Customer,
    HostedSession,
    Method,
    SubscriptionData,
)
from app.modules.billing.common.exceptions import ReconciliationRequired, SessionNotFound


class AccountPolicy:
    @staticmethod
    def hosted_registration(
        session: HostedSession, user_id: int, customer_id: str, livemode: bool
    ) -> bool:
        BillingPolicy.check_owner(session, customer_id, livemode)
        if session.mode != "setup" or session.reference != str(user_id):
            raise SessionNotFound()
        return bool(
            session.status == "complete"
            and session.linked_status == "succeeded"
            and session.linked_customer == customer_id
            and session.linked_live is livemode
            and session.registered
        )

    @staticmethod
    def default_method(customer: Customer, subscriptions: list[SubscriptionData]) -> str | None:
        default = customer.default_method
        if len(subscriptions) == 1:
            default = subscriptions[0].default_method or default
        return default

    @classmethod
    def check_method_change(
        cls,
        customer: Customer,
        subscriptions: list[SubscriptionData],
        method: Method,
        method_id: str,
        action: str,
    ) -> None:
        if len(subscriptions) > 1 or customer.deleted:
            raise ReconciliationRequired()
        if action == "remove":
            default = cls.default_method(customer, subscriptions)
            if subscriptions and (not default or default == method_id):
                raise PaymentMethodRequired()
        elif action != "default" or method.type not in ("card", "link"):
            raise SessionNotFound()
