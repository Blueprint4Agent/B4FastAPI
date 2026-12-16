from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.infrastructure.database.interface import OpenSession
from app.modules.billing.common.domain.entity import CustomerIdentity
from app.modules.billing.common.infrastructure.repository import customer_identity, lock_customer

from ..repository import AccountRepository


class SqlAccountRepository(AccountRepository):
    def __init__(
        self,
        db: OpenSession,
    ):
        self._db = db

    @asynccontextmanager
    async def locked(self, user_id: int, livemode: bool) -> AsyncIterator[CustomerIdentity | None]:
        async with self._db() as db:
            row = await lock_customer(db, user_id, livemode)
            yield customer_identity(row) if row else None
            await db.commit()
