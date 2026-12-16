from typing import Protocol


class WebhookRepository(Protocol):
    async def owner_id(self, customer_id: str, livemode: bool) -> int | None: ...
