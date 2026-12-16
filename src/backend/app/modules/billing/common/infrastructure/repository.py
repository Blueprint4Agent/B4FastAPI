from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.interface import OpenSession

from ..domain.entity import CustomerIdentity
from ..exceptions import ReconciliationRequired
from ..repository import CustomerRepository
from .schema import BillingCustomer


def customer_identity(row: BillingCustomer) -> CustomerIdentity:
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


class SqlCustomerRepository(CustomerRepository):
    def __init__(self, db: OpenSession):
        self._db = db

    async def get(self, user_id: int, livemode: bool) -> CustomerIdentity | None:
        async with self._db() as db:
            row = await db.get(BillingCustomer, (user_id, livemode))
            return customer_identity(row) if row else None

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
                return customer_identity(row)
            except IntegrityError:
                await db.rollback()
                existing = await db.get(BillingCustomer, (user_id, livemode))
                if existing is None:
                    raise
                return customer_identity(existing)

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

    async def owner_id(self, customer_id: str, livemode: bool) -> int | None:
        async with self._db() as db:
            return await db.scalar(
                select(BillingCustomer.user_id).where(
                    BillingCustomer.stripe_customer_id == customer_id,
                    BillingCustomer.livemode == livemode,
                )
            )
