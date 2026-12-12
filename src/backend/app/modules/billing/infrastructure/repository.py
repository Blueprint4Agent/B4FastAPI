from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import BillingCheckout

from ..repository import BillingRepository


class SqlBillingRepository(BillingRepository):
    def __init__(self, session: Callable[[], AsyncSession]):
        self._session = session

    async def has_checkout(self, user_id: int) -> bool:
        query = select(BillingCheckout.user_id).where(BillingCheckout.user_id == user_id)
        return await self._session().scalar(query.limit(1)) is not None
