"""Remaining webhook and reconciliation queries."""

from datetime import datetime

from sqlalchemy import or_, select

from app.common.providers.database import get_db
from app.modules.billing.infrastructure.schema import BillingCustomer


class BillingCustomers:
    @staticmethod
    async def list_reconciliation_user_ids(
        *, livemode: bool, cutoff: datetime, limit: int
    ) -> list[int]:
        async with get_db() as db:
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

    @staticmethod
    async def owner(customer_id: str, livemode: bool):
        from app.models.user import User
        from app.usecases.contracts.account import UserResponse

        async with get_db() as db:
            user = await db.scalar(
                select(User)
                .join(BillingCustomer, BillingCustomer.user_id == User.id)
                .where(
                    BillingCustomer.stripe_customer_id == customer_id,
                    BillingCustomer.livemode == livemode,
                    User.is_active.is_(True),
                )
            )
            return UserResponse.model_validate(user) if user else None
