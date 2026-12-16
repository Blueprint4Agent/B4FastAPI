from dataclasses import dataclass
from typing import Protocol

from app.modules.billing.common.interface import HostedSetup


@dataclass(frozen=True, slots=True)
class CheckoutStatus:
    id: str
    status: str
    paid: bool

    @property
    def requires_sync(self) -> bool:
        return self.status == "complete"


class BillingCheckoutModule(Protocol):
    async def authorize_deletion(self, user_id: int) -> None: ...

    async def create_checkout(self, user_id: int, plan: str, currency: str) -> HostedSetup: ...
    async def checkout_status(self, user_id: int, session_id: str) -> CheckoutStatus: ...
