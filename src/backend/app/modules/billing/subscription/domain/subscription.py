import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

from app.modules.billing.common.domain.entity import PaymentRecord
from app.modules.billing.subscription.domain.policy import SubscriptionPolicy
from app.modules.billing.subscription.exceptions import ChangeConflict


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
        subscription: PaymentRecord,
        *,
        mapped: dict[str, tuple[str, str]],
        enabled: bool,
        schedule: PaymentRecord | None,
        payment_url: str | None,
    ) -> "Subscription":
        items = subscription["items"].data
        item = items[0] if len(items) == 1 else None
        match = mapped.get(item.price.id) if item else None
        result = cls(
            plan=match[0] if match else "unknown",
            status=subscription.status,
            currency=subscription.currency,
            current_period_end=getattr(item, "current_period_end", None),
            cancel_at_period_end=subscription.cancel_at_period_end,
            has_subscription=True,
        )

        pending_update = getattr(subscription, "pending_update", None)
        result.payment_required = bool(pending_update)
        result.payment_url = payment_url
        schedule_id = getattr(subscription, "schedule", None)
        owned = not schedule_id or bool(
            schedule
            and schedule.id == schedule_id
            and getattr(schedule.metadata, "b4a_managed", None) == "period_end_v1"
            and schedule.customer == subscription.customer
        )
        result.can_manage = SubscriptionPolicy.can_manage_subscription(
            subscription,
            item,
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
                price = phase["items"][0].price if len(phase["items"]) == 1 else None
                match = mapped.get(price if isinstance(price, str) else getattr(price, "id", None))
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
                    "future": [dict(phase) for phase in future],
                    "pending_update_expires_at": getattr(pending_update, "expires_at", None),
                },
                sort_keys=True,
            ).encode()
        ).hexdigest()
        return result

    def change_target(self, plan: str, expected_version: str, now: datetime) -> str:
        if not self.can_manage or self.change_version != expected_version:
            raise ChangeConflict()
        if plan in SubscriptionPolicy.PAID_PLANS:
            if not self.current_period_end or self.current_period_end <= int(now.timestamp()) + 60:
                raise ChangeConflict()
        elif plan not in ("free", "keep"):
            raise ChangeConflict()
        return "keep" if plan == self.plan else plan
