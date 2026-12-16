from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol


class LockedSubscription(Protocol):
    @property
    def customer_id(self) -> str: ...
    @property
    def snapshot(self) -> dict | None: ...
    def save(self, snapshot: dict, subscription_id: str | None) -> None: ...


class SubscriptionRepository(Protocol):
    def subscription_lock(
        self, user_id: int, livemode: bool
    ) -> AbstractAsyncContextManager[LockedSubscription | None]: ...

    async def list_reconciliation_user_ids(
        self, *, livemode: bool, cutoff: datetime, limit: int
    ) -> list[int]: ...
