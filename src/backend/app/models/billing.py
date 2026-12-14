"""Remaining webhook, reconciliation and invoice data access and contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import or_, select

from app.common.providers.database import get_db
from app.modules.billing.infrastructure.schema import BillingCustomer
from app.usecases.contracts.billing_account import BillingSetupForm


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
    async def get(user_id: int, livemode: bool) -> BillingCustomer | None:
        async with get_db() as db:
            return await db.get(BillingCustomer, (user_id, livemode))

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


class BillingInvoiceResponse(BaseModel):
    id: str
    number: str | None = None
    created: int
    status: str
    amount: int
    currency: str
    url: str | None = None


class BillingInvoiceLine(BaseModel):
    description: str
    amount: int
    quantity: int | None = None


class BillingInvoiceDetail(BillingInvoiceResponse):
    subtotal: int
    total: int
    amount_paid: int
    amount_due: int
    pdf_url: str | None = None
    lines: list[BillingInvoiceLine]
    lines_has_more: bool = False


class BillingInvoicesResponse(BaseModel):
    items: list[BillingInvoiceResponse]
    has_more: bool
    next_cursor: str | None = None


class BillingPortalForm(BillingSetupForm):
    flow: Literal["overview", "payment_method_update", "customer_update"] = "overview"
