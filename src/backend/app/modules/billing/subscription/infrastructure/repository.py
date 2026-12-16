from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from sqlalchemy import or_, select

from app.infrastructure.database.interface import OpenSession
from app.modules.billing.common.infrastructure.repository import lock_customer
from app.modules.billing.common.infrastructure.schema import BillingCustomer

from ..repository import SubscriptionRepository


class SqlLockedSubscription:
    def __init__(self, row: BillingCustomer, customer_id: str):
        self._row = row
        self.customer_id = customer_id

    @property
    def snapshot(self) -> dict | None:
        return self._row.subscription_snapshot

    def save(self, snapshot: dict, subscription_id: str | None) -> None:
        self._row.stripe_subscription_id = subscription_id
        self._row.subscription_snapshot = snapshot
        self._row.subscription_synced_at = datetime.now(UTC)


class SqlSubscriptionRepository(SubscriptionRepository):
    def __init__(self, db: OpenSession):
        self._db = db

    async def list_reconciliation_user_ids(
        self, *, livemode: bool, cutoff: datetime, limit: int
    ) -> list[int]:
        async with self._db() as db:
            return list(
                (
                    await db.scalars(
                        select(BillingCustomer.user_id)
                        .where(
                            BillingCustomer.livemode == livemode,
                            BillingCustomer.stripe_customer_id.is_not(None),
                            or_(
                                BillingCustomer.subscription_synced_at.is_(None),
                                BillingCustomer.subscription_synced_at < cutoff,
                            ),
                        )
                        .order_by(
                            BillingCustomer.subscription_synced_at.asc().nulls_first(),
                            BillingCustomer.user_id,
                        )
                        .limit(limit)
                    )
                ).all()
            )

    @asynccontextmanager
    async def subscription_lock(
        self, user_id: int, livemode: bool
    ) -> AsyncIterator[SqlLockedSubscription | None]:
        async with self._db() as db:
            row = await lock_customer(db, user_id, livemode)
            yield (
                SqlLockedSubscription(row, row.stripe_customer_id)
                if row and row.stripe_customer_id
                else None
            )
            await db.commit()
