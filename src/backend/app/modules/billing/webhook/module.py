from collections.abc import AsyncIterable
from dataclasses import asdict

from app.modules.billing.common.access import PaymentAccess
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.webhook.exceptions import WebhookInvalid, WebhookUnavailable

from .domain.webhook import WebhookPolicy
from .interface import BillingWebhookModule, WebhookEvent, WebhookNotice
from .repository import WebhookRepository


class BillingWebhookModuleImpl(PaymentAccess, BillingWebhookModule):
    def __init__(self, repository: WebhookRepository, payments: PaymentProvider):
        super().__init__(payments)
        self._repository = repository

    async def verify_webhook(
        self, chunks: AsyncIterable[bytes], signature: str
    ) -> WebhookEvent | None:
        payload = bytearray()
        async for chunk in chunks:
            if len(payload) + len(chunk) > WebhookPolicy.MAX_BYTES:
                raise WebhookInvalid()
            payload.extend(chunk)
        if not self._payments.webhook_enabled:
            raise WebhookUnavailable()
        try:
            event = self._payments.verify_webhook(bytes(payload), signature)
        except ValueError:
            raise WebhookInvalid() from None
        mode = self._payments.livemode
        customer_id = WebhookPolicy.customer(event, mode)
        if customer_id is None:
            return None
        user_id = await self._repository.owner_id(customer_id, mode)
        if user_id is None:
            return None
        notice = WebhookPolicy.notice(event)
        return WebhookEvent(
            user_id, customer_id, WebhookNotice(**asdict(notice)) if notice else None
        )

    async def notification_plan(self, event: WebhookEvent) -> str | None:
        notice = event.notice
        if notice is None:
            return None
        async with self._provider() as client:
            if notice.price_id is None:
                # A later subscription supersedes an old cancellation.
                return (
                    None if await self.current_subscriptions(client, event.customer_id) else "Free"
                )
            subscription = await client.get_subscription(notice.subscription_id)
        return WebhookPolicy.confirmed_plan(
            subscription,
            event.customer_id,
            self._payments.livemode,
            notice.price_id,
            notice.kind,
            self._payments.known_prices(),
        )

    async def notification_language(self, customer_id: str) -> str:
        async with self._provider() as client:
            recipient = await client.get_customer(customer_id)
        return WebhookPolicy.language(recipient, customer_id, self._payments.livemode)
