from datetime import UTC, datetime, timedelta
from typing import Protocol

from ..exceptions import (
    PlanUnavailable,
    ReconciliationRequired,
    SessionNotFound,
)
from .entity import Price
from .records import Page, Portal, SubscriptionData


class OwnedResource(Protocol):
    @property
    def customer(self) -> str | None: ...
    @property
    def livemode(self) -> bool | None: ...


class BillingPolicy:
    @staticmethod
    def billing_interval(plan: str) -> str:
        return "month" if plan.endswith("monthly") else "year"

    @staticmethod
    def validated_amount(price: Price, plan: str, currency: str, livemode: bool) -> int:
        if (
            not price.active
            or price.livemode != livemode
            or price.currency != currency
            or price.amount is None
            or price.amount <= 0
            or price.scheme != "per_unit"
            or price.interval != BillingPolicy.billing_interval(plan)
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
    def check_owner(
        resource: OwnedResource,
        customer_id: str,
        livemode: bool,
    ) -> None:
        if resource.customer != customer_id or resource.livemode is not livemode:
            raise SessionNotFound()

    @staticmethod
    def current_subscriptions(page: Page[SubscriptionData]) -> list[SubscriptionData]:
        if page.has_more:
            raise ReconciliationRequired()
        return [item for item in page.data if item.status not in ("canceled", "incomplete_expired")]

    @staticmethod
    def check_portal(config: Portal, portal_id: str, livemode: bool) -> None:
        if (
            config.id != portal_id
            or not config.active
            or config.livemode != livemode
            or config.cancellation
            or config.plan_changes
            or not config.profile
            or not config.methods
            or not config.invoices
            or not {"email", "name", "address"}.issubset(config.editable)
        ):
            raise PlanUnavailable()
