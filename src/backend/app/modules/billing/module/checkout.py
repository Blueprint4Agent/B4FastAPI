from datetime import UTC, datetime

from ..domain.policy import BillingPolicy
from ..domain.provider import PaymentProvider
from ..exceptions import (
    CheckoutConflict,
    SessionNotFound,
)
from ..interface import (
    BillingCheckoutModule,
    BillingSubscriptionModule,
    CheckoutStatus,
    HostedSetup,
)
from ..repository import BillingRepository
from .access import BillingAccess


class BillingCheckoutModuleImpl(BillingAccess, BillingCheckoutModule):
    def __init__(
        self,
        repository: BillingRepository,
        payments: PaymentProvider,
        subscriptions: BillingSubscriptionModule,
    ):
        super().__init__(repository, payments)
        self._subscriptions = subscriptions

    async def create_checkout(self, user_id: int, plan: str, currency: str) -> HostedSetup:
        async with self._provider() as client:
            price_id = await self._price_id(client, plan, currency)
            customer_id = await self.customer_id(client, user_id)
            reservation = await self._repository.reserve_checkout(
                user_id, self._payments.livemode, price_id
            )
            # Read after reservation to catch completed attempts that just expired.
            if await self.current_subscriptions(client, customer_id):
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
            BillingPolicy.check_checkout(session)
            return HostedSetup(id=session.id, url=session.url)

    async def checkout_status(self, user_id: int, session_id: str) -> CheckoutStatus:
        async with self._provider() as client:
            row = await self._repository.get(user_id, self._payments.livemode)
            if not row or not row.customer_id:
                raise SessionNotFound()
            session = await client.get_checkout_session(
                session_id, params={"expand": ["subscription"]}
            )
            paid = BillingPolicy.checkout_paid(session, user_id, row.customer_id, row.livemode)
            if session.status == "complete":
                await self._subscriptions.sync_subscription(user_id)
            return CheckoutStatus(id=session.id, status=session.status, paid=paid)
