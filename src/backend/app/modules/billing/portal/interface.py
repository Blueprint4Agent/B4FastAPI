from typing import Protocol

from app.modules.billing.common.interface import HostedSetup


class BillingPortalModule(Protocol):
    async def create_portal_session(
        self, user_id: int, request_id: str, flow: str
    ) -> HostedSetup: ...
