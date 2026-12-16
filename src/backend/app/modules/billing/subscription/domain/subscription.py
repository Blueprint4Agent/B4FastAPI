import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.modules.billing.common.domain.records import Schedule, SubscriptionData
from app.modules.billing.subscription.domain.policy import SubscriptionPolicy
from app.modules.billing.subscription.exceptions import ChangeConflict


@dataclass(frozen=True, slots=True)
class PlanChange:
    action: Literal["cancel", "resume", "upgrade", "schedule"]
    target: str


@dataclass(slots=True)
class Subscription:
    plan: str
    status: str
    currency: str | None = None
    current_period_end: int | None = None
    cancel_at_period_end: bool = False
    has_subscription: bool = False
    can_manage: bool = False
    payment_required: bool = False
    payment_url: str | None = None
    change_version: str | None = None
    pending_plan: str | None = None
    pending_effective_at: int | None = None

    @classmethod
    def from_provider(
        cls,
        subscription: SubscriptionData,
        *,
        mapped: dict[str, tuple[str, str]],
        enabled: bool,
        schedule: Schedule | None,
        payment_url: str | None,
    ) -> "Subscription":
        match = mapped.get(subscription.price_id)
        result = cls(
            plan=match[0] if match else "unknown",
            status=subscription.status,
            currency=subscription.currency,
            current_period_end=subscription.period_end,
            cancel_at_period_end=subscription.cancel_at_period_end,
            has_subscription=True,
        )

        result.payment_required = subscription.pending_update
        result.payment_url = payment_url
        schedule_id = subscription.schedule
        owned = not schedule_id or bool(
            schedule
            and schedule.id == schedule_id
            and schedule.managed
            and schedule.customer == subscription.customer
        )
        result.can_manage = SubscriptionPolicy.can_manage_subscription(
            subscription,
            enabled=enabled,
            owned=owned,
            plan=result.plan,
            period_end=result.current_period_end,
        )
        if subscription.cancel_at_period_end:
            result.pending_plan = "free"
            result.pending_effective_at = result.current_period_end
        future = []
        if schedule:
            future = (
                [
                    phase
                    for phase in schedule.phases
                    if phase.start_date >= result.current_period_end
                ]
                if result.current_period_end
                else []
            )
            if owned and future:
                phase = future[0]
                match = mapped.get(phase.price_id)
                if match:
                    result.pending_plan = match[0]
                    result.pending_effective_at = phase.start_date
                else:
                    result.can_manage = False
        result.change_version = hashlib.sha256(
            json.dumps(
                {
                    "id": subscription.id,
                    "plan": result.plan,
                    "currency": result.currency,
                    "status": result.status,
                    "end": result.current_period_end,
                    "cancel": subscription.cancel_at_period_end,
                    "schedule": schedule_id,
                    "future": [json.loads(phase.revision) for phase in future],
                    "pending_update_expires_at": subscription.pending_expires_at,
                },
                sort_keys=True,
            ).encode()
        ).hexdigest()
        return result

    def needs_schedule_recovery(self, schedule_id: str | None, plan: str) -> bool:
        return bool(schedule_id) and not self.can_manage and plan in SubscriptionPolicy.PAID_PLANS

    def require_change_version(self, expected_version: str) -> None:
        if not self.can_manage or self.change_version != expected_version:
            raise ChangeConflict()

    def plan_change(self, plan: str, expected_version: str, now: datetime) -> PlanChange:
        self.require_change_version(expected_version)
        if plan == "free":
            return PlanChange("cancel", plan)
        if plan == "keep":
            return PlanChange("resume", plan)
        if plan not in SubscriptionPolicy.PAID_PLANS:
            raise ChangeConflict()
        if not self.current_period_end or self.current_period_end <= int(now.timestamp()) + 60:
            raise ChangeConflict()
        if plan == self.plan:
            return PlanChange("resume", "keep")
        if SubscriptionPolicy.is_upgrade(self.plan, plan):
            return PlanChange("upgrade", plan)
        return PlanChange("schedule", plan)
