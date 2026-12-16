from app.common.health import IntegrationMonitor
from app.modules.billing.common.access import (
    billing_settings,
    payment_session,
    portal_configuration_id,
    validated_price,
)
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.common.interface import BillingSettings

from .interface import BillingOperationsModule


class BillingOperationsModuleImpl(BillingOperationsModule):
    def __init__(self, payments: PaymentProvider, monitor: IntegrationMonitor):
        self._payments = payments
        self._monitor = monitor

    def config(self) -> BillingSettings:
        return billing_settings(self._payments)

    async def health(self, enabled: bool) -> dict:
        return await self._monitor.check("billing", enabled, self.check_connection)

    async def initialize(self) -> bool:
        async with self._payments.startup_session() as client:
            if client is None:
                return False
            await client.check_connection()
            if self._payments.portal_id:
                await portal_configuration_id(self._payments, client)
            for (plan, currency), price_id in self._payments.price_ids().items():
                await validated_price(self._payments, client, plan, currency, price_id)
        return True

    async def check_connection(self) -> None:
        async with payment_session(self._payments) as client:
            await client.check_connection()
