from contextlib import AbstractAsyncContextManager

from ..domain.entity import PaymentRecord
from ..domain.policy import BillingPolicy
from ..domain.provider import PaymentProvider, PaymentSession
from ..exceptions import (
    BillingDisabled,
    PlanUnavailable,
)
from ..interface import (
    BillingSettings,
    PlanPrice,
)
from ..repository import BillingRepository


class PaymentAccess:
    def __init__(self, payments: PaymentProvider):
        self._payments = payments

    def config(self) -> BillingSettings:
        provider = self._payments
        return BillingSettings(
            provider.enabled and not provider.configuration_errors(),
            provider.livemode,
            provider.publishable_key,
        )

    async def price(
        self, session: PaymentSession, plan: str, currency: str, price_id: str
    ) -> PlanPrice:
        price = await session.price(price_id)
        amount = BillingPolicy.validated_amount(price, plan, currency, self._payments.livemode)
        return PlanPrice(plan, currency, amount)

    def _provider(self) -> AbstractAsyncContextManager[PaymentSession]:
        if not self.config().enabled:
            raise BillingDisabled()
        return self._payments.session()

    async def current_subscriptions(
        self, client: PaymentSession, customer_id: str
    ) -> list[PaymentRecord]:
        subscriptions = await client.list_subscriptions(
            params={
                "customer": customer_id,
                "status": "all",
                "limit": 100,
            }
        )
        return BillingPolicy.current_subscriptions(subscriptions)

    async def _price_id(self, client: PaymentSession, plan: str, currency: str | None) -> str:
        if not currency:
            raise PlanUnavailable()
        price_id = self._payments.price_ids().get((plan, currency))
        if not price_id:
            raise PlanUnavailable()
        await self.price(client, plan, currency, price_id)
        return price_id

    async def portal_configuration_id(self, client: PaymentSession) -> str:
        portal_id = self._payments.portal_id
        if not portal_id:
            raise PlanUnavailable()
        config = await client.get_portal_configuration(portal_id)
        BillingPolicy.check_portal(config, portal_id, self._payments.livemode)
        return config.id


class BillingAccess(PaymentAccess):
    def __init__(self, repository: BillingRepository, payments: PaymentProvider):
        super().__init__(payments)
        self._repository = repository

    async def customer_id(self, client: PaymentSession, user_id: int) -> str:
        livemode = self._payments.livemode
        row = await self._repository.reserve(user_id, livemode)
        if row.customer_id:
            return row.customer_id
        BillingPolicy.check_reservation(row.created_at)
        customer = await client.create_customer(
            params={"metadata": {"billing_identity": row.creation_key, "user_id": str(user_id)}},
            idempotency_key=f"billing-customer:{row.creation_key}",
        )
        return await self._repository.bind(user_id, livemode, customer.id)
