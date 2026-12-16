from datetime import UTC, datetime, timedelta

from ..exceptions import (
    PlanUnavailable,
    ReconciliationRequired,
    SessionNotFound,
)
from .entity import PaymentRecord, Price


class BillingPolicy:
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
        if (
            getattr(resource, "customer", None) != customer_id
            or getattr(resource, "livemode", None) is not livemode
        ):
            raise SessionNotFound()

    @staticmethod
    def current_subscriptions(page: PaymentRecord) -> list[PaymentRecord]:
        if page.has_more:
            raise ReconciliationRequired()
        return [item for item in page.data if item.status not in ("canceled", "incomplete_expired")]

    @staticmethod
    def check_portal(config: PaymentRecord, portal_id: str, livemode: bool) -> None:
        features = config.features
        if (
            config.id != portal_id
            or not config.active
            or config.livemode != livemode
            or features.subscription_cancel.enabled
            or features.subscription_update.enabled
            or not features.customer_update.enabled
            or not features.payment_method_update.enabled
            or not features.invoice_history.enabled
            or not {"email", "name", "address"}.issubset(features.customer_update.allowed_updates)
        ):
            raise PlanUnavailable()
