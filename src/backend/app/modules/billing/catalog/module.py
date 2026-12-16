from app.modules.billing.common.access import billing_settings, validated_price
from app.modules.billing.common.domain.provider import PaymentProvider

from .interface import BillingCatalogModule, PlanCatalog


class BillingCatalogModuleImpl(BillingCatalogModule):
    def __init__(self, payments: PaymentProvider):
        self._payments = payments

    async def plans(self) -> PlanCatalog:
        config = billing_settings(self._payments)
        if not config.enabled:
            return PlanCatalog(False, config.livemode, ())
        async with self._payments.session() as session:
            prices = [
                await validated_price(self._payments, session, plan, currency, price_id)
                for (plan, currency), price_id in self._payments.price_ids().items()
            ]
        return PlanCatalog(True, config.livemode, tuple(prices))
