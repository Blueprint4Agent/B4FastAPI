from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.infrastructure.database.interface import CurrentSession, OpenSession
from app.modules.billing.checkout.domain.entity import CheckoutReservation

from ..repository import CheckoutRepository
from .schema import BillingCheckout


def _reservation(row: BillingCheckout) -> CheckoutReservation:
    return CheckoutReservation(row.creation_key, row.price_id, row.expires_at)


class SqlCheckoutRepository(CheckoutRepository):
    def __init__(self, db: OpenSession, session: CurrentSession):
        self._session = session
        self._db = db

    async def has_checkout(self, user_id: int) -> bool:
        query = select(BillingCheckout.user_id).where(BillingCheckout.user_id == user_id)
        return await self._session().scalar(query.limit(1)) is not None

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
