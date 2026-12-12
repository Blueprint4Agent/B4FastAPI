from typing import Protocol


class BillingRepository(Protocol):
    async def has_checkout(self, user_id: int) -> bool: ...
