from collections.abc import AsyncIterable
from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.billing.subscription.interface import BillingSubscriptionModule
from app.modules.billing.webhook.interface import BillingWebhookModule
from app.modules.notification.inbox.interface import InboxModule
from app.modules.notification.outbox.interface import OutboxModule
from app.modules.user.directory.interface import DirectoryModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    chunks: AsyncIterable[bytes] = field(repr=False)
    signature: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    status: str = "received"


class ReceiveWebhook(BaseUseCase[Input, Output]):
    def __init__(
        self,
        billing: BillingWebhookModule,
        subscriptions: BillingSubscriptionModule,
        directory: DirectoryModule,
        inbox: InboxModule,
        outbox: OutboxModule,
        access: AccessSettings,
    ):
        self._billing = billing
        self._subscriptions = subscriptions
        self._directory = directory
        self._inbox = inbox
        self._outbox = outbox
        self._access = access

    async def execute(self, data: Input) -> Output:
        event = await self._billing.verify_webhook(data.chunks, data.signature)
        if event is None:
            return Output()
        user = await self._directory.notification_recipient(event.user_id)
        if user is None:
            return Output()
        await self._subscriptions.sync_subscription(event.user_id)
        plan = await self._billing.notification_plan(event)
        notice = event.notice
        if plan is None or notice is None:
            return Output()
        if await self._inbox.deliver(
            key=notice.key,
            user_id=event.user_id,
            kind=notice.kind,
            title=notice.title,
            body=plan,
            action_path="/settings?section=billing",
        ):
            await self._inbox.changed(event.user_id)
        if not self._access.email:
            return Output()
        language = await self._billing.notification_language(event.customer_id)
        if await self._outbox.enqueue(
            notice.key,
            notice.kind,
            previous_key=notice.previous_key,
            email=user["email"],
            name=user["name"],
            plan=plan,
            language=language,
        ):
            await self._outbox.wake_delivery()
        return Output()
