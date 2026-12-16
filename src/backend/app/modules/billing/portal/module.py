from app.modules.billing.common.access import BillingAccess
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.common.exceptions import PlanUnavailable
from app.modules.billing.common.interface import HostedSetup
from app.modules.billing.common.repository import CustomerRepository
from app.modules.billing.portal.domain.policy import PortalPolicy

from .interface import BillingPortalModule


class BillingPortalModuleImpl(BillingAccess, BillingPortalModule):
    def __init__(self, customers: CustomerRepository, payments: PaymentProvider):
        super().__init__(customers, payments)

    async def create_portal_session(self, user_id: int, request_id: str, flow: str) -> HostedSetup:
        if not self._payments.portal_id:
            raise PlanUnavailable()
        async with self._provider() as client:
            configuration_id = await self.portal_configuration_id(client)
            customer_id = await self.customer_id(client, user_id)
            return_url = PortalPolicy.portal_return_url(self._payments.setup_cancel_url)
            params = {
                "customer": customer_id,
                "configuration": configuration_id,
                "return_url": return_url,
            }
            if flow == "payment_method_update":
                params["flow_data"] = {
                    "type": flow,
                    "after_completion": {
                        "type": "redirect",
                        "redirect": {"return_url": return_url},
                    },
                }
            session = await client.create_portal_session(
                params=params,
                idempotency_key=f"billing-portal:{customer_id}:{request_id}",
            )
            return HostedSetup(id=session.id, url=session.url)
