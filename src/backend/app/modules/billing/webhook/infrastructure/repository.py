from sqlalchemy import select

from app.infrastructure.database.interface import OpenSession
from app.modules.billing.common.infrastructure.schema import BillingCustomer

from ..repository import WebhookRepository


class SqlWebhookRepository(WebhookRepository):
    def __init__(self, db: OpenSession):
        self._db = db

    async def owner_id(self, customer_id: str, livemode: bool) -> int | None:
        async with self._db() as db:
            return await db.scalar(
                select(BillingCustomer.user_id).where(
                    BillingCustomer.stripe_customer_id == customer_id,
                    BillingCustomer.livemode == livemode,
                )
            )
