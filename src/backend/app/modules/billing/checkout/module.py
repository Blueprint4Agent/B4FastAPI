from datetime import UTC, datetime

from app.modules.billing.checkout.domain.policy import CheckoutPolicy
from app.modules.billing.checkout.exceptions import CheckoutConflict
from app.modules.billing.common.access import (
    current_subscriptions,
    payment_session,
    price_id_for,
    resolve_customer_id,
)
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.common.exceptions import SessionNotFound
from app.modules.billing.common.interface import HostedSetup
from app.modules.billing.common.repository import CustomerRepository

from .interface import BillingCheckoutModule, CheckoutStatus
from .repository import CheckoutRepository


class BillingCheckoutModuleImpl(BillingCheckoutModule):
    def __init__(
        self,
        customers: CustomerRepository,
        repository: CheckoutRepository,
        payments: PaymentProvider,
    ):
        self._customers = customers
        self._payments = payments
        self._repository = repository

    async def authorize_deletion(self, user_id: int) -> None:
        CheckoutPolicy.authorize_deletion(await self._repository.has_checkout(user_id))

    async def create_checkout(self, user_id: int, plan: str, currency: str) -> HostedSetup:
        async with payment_session(self._payments) as client:
            price_id = await price_id_for(self._payments, client, plan, currency)
            customer_id = await resolve_customer_id(
                self._customers, self._payments, client, user_id
            )
            reservation = await self._repository.reserve_checkout(
                user_id, self._payments.livemode, price_id
            )
            # Read after reservation to catch completed attempts that just expired.
            if await current_subscriptions(client, customer_id):
                raise CheckoutConflict()
            expires_at = reservation.checked_expiry(price_id, datetime.now(UTC))
            session = await client.create_checkout_session(
                params={
                    "mode": "subscription",
                    "customer": customer_id,
                    "client_reference_id": str(user_id),
                    "line_items": [{"price": price_id, "quantity": 1}],
                    "payment_method_types": ["card", "link"],
                    **self._payments.checkout_urls(),
                    "expires_at": expires_at,
                    "subscription_data": {"metadata": {"user_id": str(user_id)}},
                },
                idempotency_key=f"billing-checkout:{customer_id}:{reservation.creation_key}",
            )
            CheckoutPolicy.check_checkout(session)
            return HostedSetup(id=session.id, url=session.url)

    async def checkout_status(self, user_id: int, session_id: str) -> CheckoutStatus:
        async with payment_session(self._payments) as client:
            row = await self._customers.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                raise SessionNotFound()
            session = await client.get_checkout_session(
                session_id, params={"expand": ["subscription"]}
            )
            paid = CheckoutPolicy.checkout_paid(session, user_id, row.customer_id, row.livemode)
            return CheckoutStatus(id=session.id, status=session.status, paid=paid)
