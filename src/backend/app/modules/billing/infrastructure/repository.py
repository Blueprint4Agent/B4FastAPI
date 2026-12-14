from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.entity import CheckoutReservation, CustomerIdentity
from ..exceptions import ReconciliationRequired
from ..repository import BillingRepository
from .schema import BillingCheckout, BillingCustomer


def _identity(row: BillingCustomer) -> CustomerIdentity:
    return CustomerIdentity(
        row.stripe_customer_id,
        row.creation_key,
        row.created_at,
        row.livemode,
        row.subscription_snapshot,
    )


async def lock_customer(db: AsyncSession, user_id: int, livemode: bool) -> BillingCustomer | None:
    if db.bind.dialect.name == "sqlite":
        await db.execute(text("BEGIN IMMEDIATE"))
    return await db.scalar(
        select(BillingCustomer)
        .where(BillingCustomer.user_id == user_id, BillingCustomer.livemode == livemode)
        .with_for_update()
    )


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


def _reservation(row: BillingCheckout) -> CheckoutReservation:
    return CheckoutReservation(row.creation_key, row.price_id, row.expires_at)


class SqlBillingRepository(BillingRepository):
    def __init__(
        self,
        session: Callable[[], AsyncSession],
        db: Callable[[], AbstractAsyncContextManager[AsyncSession]],
    ):
        self._db = db
        self._session = session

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

    async def owner_id(self, customer_id: str, livemode: bool) -> int | None:
        async with self._db() as db:
            return await db.scalar(
                select(BillingCustomer.user_id).where(
                    BillingCustomer.stripe_customer_id == customer_id,
                    BillingCustomer.livemode == livemode,
                )
            )

    async def has_checkout(self, user_id: int) -> bool:
        query = select(BillingCheckout.user_id).where(BillingCheckout.user_id == user_id)
        return await self._session().scalar(query.limit(1)) is not None

    async def get(self, user_id: int, livemode: bool) -> CustomerIdentity | None:
        async with self._db() as db:
            row = await db.get(BillingCustomer, (user_id, livemode))
            return _identity(row) if row else None

    @asynccontextmanager
    async def locked(self, user_id: int, livemode: bool) -> AsyncIterator[CustomerIdentity | None]:
        async with self._db() as db:
            row = await lock_customer(db, user_id, livemode)
            yield _identity(row) if row else None
            await db.commit()

    async def reserve(self, user_id: int, livemode: bool) -> CustomerIdentity:
        # Commit the retry identity before remote I/O so a timeout cannot rotate the key.
        existing = await self.get(user_id, livemode)
        if existing is not None:
            return existing
        async with self._db() as db:
            row = BillingCustomer(
                user_id=user_id,
                livemode=livemode,
                creation_key=str(uuid4()),
                created_at=datetime.now(UTC),
            )
            db.add(row)
            try:
                await db.commit()
                return _identity(row)
            except IntegrityError:
                await db.rollback()
                existing = await db.get(BillingCustomer, (user_id, livemode))
                if existing is None:
                    raise
                return _identity(existing)

    async def bind(self, user_id: int, livemode: bool, customer_id: str) -> str:
        async with self._db() as db:
            await db.execute(
                update(BillingCustomer)
                .where(
                    BillingCustomer.user_id == user_id,
                    BillingCustomer.livemode == livemode,
                    BillingCustomer.stripe_customer_id.is_(None),
                )
                .values(stripe_customer_id=customer_id)
            )
            await db.commit()
            result = await db.scalar(
                select(BillingCustomer.stripe_customer_id).where(
                    BillingCustomer.user_id == user_id, BillingCustomer.livemode == livemode
                )
            )
            if result is None:
                raise ReconciliationRequired()
            return result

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

    async def reserve_checkout(
        self, user_id: int, livemode: bool, price_id: str
    ) -> CheckoutReservation:
        now = datetime.now(UTC)
        values = dict(
            creation_key=str(uuid4()), price_id=price_id, expires_at=now + timedelta(hours=1)
        )
        async with self._db() as db:
            await db.execute(
                update(BillingCheckout)
                .where(
                    BillingCheckout.user_id == user_id,
                    BillingCheckout.livemode == livemode,
                    BillingCheckout.expires_at <= now,
                )
                .values(**values)
            )
            await db.commit()
            row = await db.get(BillingCheckout, (user_id, livemode))
            if row is not None:
                return _reservation(row)
            row = BillingCheckout(user_id=user_id, livemode=livemode, **values)
            db.add(row)
            try:
                await db.commit()
                return _reservation(row)
            except IntegrityError:
                await db.rollback()
                existing = await db.get(BillingCheckout, (user_id, livemode))
                if existing is None:
                    raise
                return _reservation(existing)
