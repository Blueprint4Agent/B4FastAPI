from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SubscriptionInfo:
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


class BillingSubscriptionModule(Protocol):
    async def subscription(self, user_id: int) -> SubscriptionInfo: ...
    async def reconciliation_user_ids(self) -> list[int]: ...
    async def try_sync_subscription(self, user_id: int) -> bool: ...
    async def sync_subscription(self, user_id: int) -> SubscriptionInfo: ...
    async def change_subscription(
        self, user_id: int, plan: str, expected_version: str, request_id: str
    ) -> SubscriptionInfo: ...
