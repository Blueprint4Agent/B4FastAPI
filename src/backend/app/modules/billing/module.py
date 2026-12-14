from .domain.policy import BillingPolicy
from .domain.provider import PaymentProvider, PaymentSession
from .interface import BillingModule, BillingSettings, PlanCatalog, PlanPrice
from .repository import BillingRepository


class BillingModuleImpl(BillingModule):
    def __init__(self, repository: BillingRepository, payments: PaymentProvider):
        self._payments = payments
        self._repository = repository

    async def authorize_deletion(self, user_id: int) -> None:
        BillingPolicy.authorize_deletion(await self._repository.has_checkout(user_id))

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

    async def plans(self) -> PlanCatalog:
        config = self.config()
        if not config.enabled:
            return PlanCatalog(False, config.livemode, ())
        async with self._payments.session() as session:
            prices = [
                await self.price(session, plan, currency, price_id)
                for (plan, currency), price_id in self._payments.price_ids().items()
            ]
        return PlanCatalog(True, config.livemode, tuple(prices))
