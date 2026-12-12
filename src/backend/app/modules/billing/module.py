from .domain.policy import BillingPolicy
from .interface import BillingModule
from .repository import BillingRepository


class BillingModuleImpl(BillingModule):
    def __init__(self, repository: BillingRepository):
        self._repository = repository

    async def authorize_deletion(self, user_id: int) -> None:
        BillingPolicy.authorize_deletion(await self._repository.has_checkout(user_id))
