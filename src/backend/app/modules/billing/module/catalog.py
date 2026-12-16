from ..interface import (
    BillingCatalogModule,
    PlanCatalog,
)
from .access import PaymentAccess


class BillingCatalogModuleImpl(PaymentAccess, BillingCatalogModule):
    async def initialize(self) -> bool:
        async with self._payments.startup_session() as client:
            if client is None:
                return False
            await client.check_connection()
            if self._payments.portal_id:
                await self.portal_configuration_id(client)
            for (plan, currency), price_id in self._payments.price_ids().items():
                await self.price(client, plan, currency, price_id)
        return True

    async def check_connection(self) -> None:
        async with self._provider() as client:
            await client.check_connection()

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
