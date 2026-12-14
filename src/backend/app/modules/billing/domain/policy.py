from datetime import UTC, datetime, timedelta

from ..exceptions import (
    BillingReviewRequired,
    PaymentMethodRequired,
    PlanUnavailable,
    ReconciliationRequired,
    SessionNotFound,
)
from .entity import PaymentRecord, Price


class BillingPolicy:
    @staticmethod
    def authorize_deletion(has_checkout: bool) -> None:
        if has_checkout:
            raise BillingReviewRequired()

    @staticmethod
    def validated_amount(price: Price, plan: str, currency: str, livemode: bool) -> int:
        if (
            not price.active
            or price.livemode != livemode
            or price.currency != currency
            or price.amount is None
            or price.amount <= 0
            or price.scheme != "per_unit"
            or price.interval != ("month" if plan.endswith("monthly") else "year")
            or price.interval_count != 1
            or price.usage != "licensed"
        ):
            raise PlanUnavailable()
        return price.amount

    @staticmethod
    def check_reservation(created_at: datetime) -> None:
        # Stop short of the provider's 24-hour idempotency retention window.
        if datetime.now(UTC) - created_at.replace(tzinfo=UTC) >= timedelta(hours=23):
            raise ReconciliationRequired()

    @staticmethod
    def check_owner(resource: PaymentRecord, customer_id: str, livemode: bool) -> None:
        if resource.customer != customer_id or resource.livemode != livemode:
            raise SessionNotFound()

    @classmethod
    def hosted_registration(
        cls, session: PaymentRecord, user_id: int, customer_id: str, livemode: bool
    ) -> bool:
        cls.check_owner(session, customer_id, livemode)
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
    def current_subscriptions(page: PaymentRecord) -> list[PaymentRecord]:
        if page.has_more:
            raise ReconciliationRequired()
        return [item for item in page.data if item.status not in ("canceled", "incomplete_expired")]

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
