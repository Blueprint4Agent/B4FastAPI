"""Legacy subscription snapshots, checkout reservations and remaining billing contracts."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError

from app.common.providers.database import get_db
from app.modules.billing.infrastructure.repository import lock_customer
from app.modules.billing.infrastructure.schema import BillingCheckout, BillingCustomer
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
    def save_subscription_snapshot(
        row: BillingCustomer,
        snapshot: "BillingSubscriptionResponse",
        subscription_id: str | None = None,
    ) -> "BillingSubscriptionResponse":
        """Update only a row yielded by locked(); its context owns the commit."""
        row.stripe_subscription_id = subscription_id
        row.subscription_snapshot = snapshot.model_dump(mode="json")
        row.subscription_synced_at = datetime.now(UTC)
        return snapshot

    @staticmethod
    @asynccontextmanager
    async def locked(user_id: int, livemode: bool) -> AsyncIterator[BillingCustomer | None]:
        """Serialize changes across workers; release the lock when provider work finishes."""
        async with get_db() as db:
            row = await lock_customer(db, user_id, livemode)
            yield row
            await db.commit()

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


class BillingCheckouts:
    @staticmethod
    async def reserve(user_id: int, livemode: bool, price_id: str) -> BillingCheckout:
        from datetime import timedelta

        now = datetime.now(UTC)
        values = dict(
            creation_key=str(uuid4()), price_id=price_id, expires_at=now + timedelta(hours=1)
        )
        async with get_db() as db:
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
                return row
            row = BillingCheckout(user_id=user_id, livemode=livemode, **values)
            db.add(row)
            try:
                await db.commit()
                return row
            except IntegrityError:
                await db.rollback()
                existing = await db.get(BillingCheckout, (user_id, livemode))
                if existing is None:
                    raise
                return existing


class BillingCheckoutForm(BillingSetupForm):
    plan: Literal["monthly", "annual", "pro_monthly", "pro_annual"]
    currency: Literal["krw", "usd"]


class BillingSubscriptionResponse(BaseModel):
    plan: Literal["free", "monthly", "annual", "pro_monthly", "pro_annual", "unknown"]
    status: str
    currency: str | None = None
    current_period_end: int | None = None
    cancel_at_period_end: bool = False
    has_subscription: bool = False
    can_manage: bool = False
    payment_required: bool = False
    payment_url: str | None = None
    change_version: str | None = None
    pending_plan: Literal["free", "monthly", "annual", "pro_monthly", "pro_annual"] | None = None
    pending_effective_at: int | None = None


class BillingCheckoutStatusResponse(BaseModel):
    id: str
    status: Literal["open", "complete", "expired"]
    paid: bool


class BillingChangeForm(BillingSetupForm):
    plan: Literal["free", "monthly", "annual", "pro_monthly", "pro_annual", "keep"]
    expected_version: str = Field(pattern=r"^[a-f0-9]{64}$")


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
