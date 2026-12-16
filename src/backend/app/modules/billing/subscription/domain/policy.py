from dataclasses import replace
from datetime import timedelta

from app.modules.billing.common.domain.records import Schedule, SubscriptionData
from app.modules.billing.subscription.exceptions import ChangeConflict


class SubscriptionPolicy:
    RECONCILIATION_AGE = timedelta(minutes=5)

    RECONCILIATION_LIMIT = 50

    PAID_PLANS = ("monthly", "annual", "pro_monthly", "pro_annual")

    @staticmethod
    def single_for_change(records: list[SubscriptionData]) -> SubscriptionData:
        if len(records) != 1:
            raise ChangeConflict()
        return records[0]

    @staticmethod
    def require_matching_schedule(schedule: Schedule, subscription: SubscriptionData) -> None:
        if schedule.id != subscription.schedule or schedule.customer != subscription.customer:
            raise ChangeConflict()

    @staticmethod
    def before_schedule_creation(
        schedule: Schedule, subscription: SubscriptionData
    ) -> SubscriptionData:
        """Reconstruct the state before an interrupted schedule change."""
        SubscriptionPolicy.require_matching_schedule(schedule, subscription)
        if not SubscriptionPolicy._is_unmodified_schedule(schedule, subscription):
            raise ChangeConflict()
        return replace(subscription, schedule=None)

    @staticmethod
    def _is_unmodified_schedule(schedule: Schedule, subscription: SubscriptionData) -> bool:
        # A failed second step may leave an unmodified schedule without our metadata.
        phases = schedule.phases
        if len(phases) > 1 or schedule.annotated:
            return False
        if not phases:
            return True
        return bool(
            subscription.price_id
            and phases[0].price_id == subscription.price_id
            and phases[0].quantity == 1
        )

    @staticmethod
    def is_upgrade(plan: str, target: str) -> bool:
        return target.startswith("pro_") and plan in ("monthly", "annual")

    @staticmethod
    def can_manage_subscription(
        subscription: SubscriptionData,
        *,
        enabled: bool,
        owned: bool,
        plan: str,
        period_end: int | None,
    ) -> bool:
        return bool(
            enabled
            and subscription.status == "active"
            and not subscription.pending_update
            and plan in SubscriptionPolicy.PAID_PLANS
            and period_end
            and subscription.item_id
            and subscription.quantity == 1
            and subscription.automatic
            and not subscription.has_adjustments
            and owned
        )
