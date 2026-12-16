from collections.abc import AsyncIterable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class WebhookNotice:
    subscription_id: str
    kind: str
    key: str
    price_id: str | None
    previous_key: str | None

    @property
    def title(self) -> str:
        return "Subscription started" if self.kind == "subscription_started" else "Plan changed"


@dataclass(frozen=True, slots=True)
class WebhookEvent:
    user_id: int
    customer_id: str
    notice: WebhookNotice | None


class BillingWebhookModule(Protocol):
    async def verify_webhook(
        self, chunks: AsyncIterable[bytes], signature: str
    ) -> WebhookEvent | None: ...
    async def notification_plan(self, event: WebhookEvent) -> str | None: ...
    async def notification_language(self, customer_id: str) -> str: ...
