from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..exceptions import (
    BillingReviewRequired,
    CheckoutConflict,
    PaymentMethodRequired,
    PlanUnavailable,
    ReconciliationRequired,
    SessionNotFound,
)
from .entity import PaymentRecord, Price


class BillingPolicy:
    RECONCILIATION_AGE = timedelta(minutes=5)
    RECONCILIATION_LIMIT = 50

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
        if (
            getattr(resource, "customer", None) != customer_id
            or getattr(resource, "livemode", None) is not livemode
        ):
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

    PAID_PLANS = ("monthly", "annual", "pro_monthly", "pro_annual")

    @staticmethod
    def check_checkout(session: PaymentRecord) -> None:
        if session.status != "open" or not session.url:
            raise CheckoutConflict()

    @classmethod
    def checkout_paid(
        cls, session: PaymentRecord, user_id: int, customer_id: str, livemode: bool
    ) -> bool:
        cls.check_owner(session, customer_id, livemode)
        if session.mode != "subscription" or session.client_reference_id != str(user_id):
            raise SessionNotFound()
        subscription = session.subscription
        return bool(
            session.status == "complete"
            and session.payment_status == "paid"
            and subscription
            and not isinstance(subscription, str)
            and subscription.customer == customer_id
            and getattr(subscription, "livemode", None) == livemode
            and subscription.status == "active"
        )

    @staticmethod
    def payment_url(url: str | None) -> str | None:
        if not url:
            return None
        try:
            parsed = urlsplit(url)
            if (
                parsed.scheme == "https"
                and parsed.hostname in ("invoice.stripe.com", "pay.stripe.com")
                and not parsed.username
                and not parsed.password
                and not parsed.port
            ):
                return url
        except ValueError:
            return None
        return None

    @staticmethod
    def can_recover_schedule(schedule: PaymentRecord, subscription: PaymentRecord) -> bool:
        # A failed second step may leave an unmodified schedule without our metadata.
        phases = schedule.phases
        if (
            schedule.customer != subscription.customer
            or len(phases) > 1
            or schedule.get("metadata", {})
        ):
            return False
        if not phases:
            return True
        items = phases[0]["items"]
        current = subscription["items"].data
        return (
            len(items) == 1
            and len(current) == 1
            and items[0].price == current[0].price.id
            and getattr(items[0], "quantity", 1) == 1
        )

    @staticmethod
    def is_upgrade(plan: str, target: str) -> bool:
        return target.startswith("pro_") and plan in ("monthly", "annual")

    @staticmethod
    def can_manage_subscription(
        subscription: PaymentRecord,
        item: PaymentRecord | None,
        *,
        enabled: bool,
        owned: bool,
        plan: str,
        period_end: int | None,
    ) -> bool:
        return bool(
            enabled
            and subscription.status == "active"
            and not subscription.get("pending_update")
            and plan in BillingPolicy.PAID_PLANS
            and period_end
            and item
            and getattr(item, "quantity", 1) == 1
            and getattr(subscription, "collection_method", "charge_automatically")
            == "charge_automatically"
            and not getattr(subscription, "discounts", [])
            and not getattr(subscription, "default_tax_rates", [])
            and not getattr(item, "discounts", [])
            and not getattr(item, "tax_rates", [])
            and not getattr(subscription, "trial_end", None)
            and not getattr(subscription, "pause_collection", None)
            and not getattr(subscription, "transfer_data", None)
            and owned
        )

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

    @staticmethod
    def portal_return_url(cancel_url: str) -> str:
        parts = urlsplit(cancel_url)
        query = [
            (k, v)
            for k, v in parse_qsl(parts.query)
            if k not in ("billing_setup", "billing_checkout", "section")
        ]
        query.append(("section", "billing"))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
