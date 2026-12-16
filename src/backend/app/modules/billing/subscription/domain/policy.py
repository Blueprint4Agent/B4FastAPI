from datetime import timedelta
from urllib.parse import urlsplit

from app.modules.billing.common.domain.entity import PaymentRecord


class SubscriptionPolicy:
    RECONCILIATION_AGE = timedelta(minutes=5)

    RECONCILIATION_LIMIT = 50

    PAID_PLANS = ("monthly", "annual", "pro_monthly", "pro_annual")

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
            and plan in SubscriptionPolicy.PAID_PLANS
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
