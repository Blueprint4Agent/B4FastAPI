from typing import Protocol


class BillingModule(Protocol):
    async def authorize_deletion(self, user_id: int) -> None: ...
