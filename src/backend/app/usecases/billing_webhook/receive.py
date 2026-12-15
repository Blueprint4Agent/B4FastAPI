from collections.abc import AsyncIterable
from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.billing.interface import BillingModule
from app.modules.inbox.interface import InboxModule
from app.modules.notification.interface import NotificationModule
from app.modules.user.interface import AccountModule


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
        billing: BillingModule,
        accounts: AccountModule,
        inbox: InboxModule,
        mail: NotificationModule,
        access: AccessSettings,
    ):
        self._billing = billing
        self._accounts = accounts
        self._inbox = inbox
        self._mail = mail
        self._access = access

    async def execute(self, data: Input) -> Output:
        event = await self._billing.verify_webhook(data.chunks, data.signature)
        if event is None:
            return Output()
        user = await self._accounts.notification_recipient(event.user_id)
        if user is None:
            return Output()
        plan = await self._billing.refresh_from_webhook(event)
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
        if await self._mail.enqueue(
            notice.key,
            notice.kind,
            previous_key=notice.previous_key,
            email=user["email"],
            name=user["name"],
            plan=plan,
            language=language,
        ):
            await self._mail.wake_delivery()
        return Output()


@errors(
    "BILLING_WEBHOOK_INVALID",
    "BILLING_WEBHOOK_UNAVAILABLE",
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
@inject
async def receive(
    chunks: AsyncIterable[bytes],
    signature: str,
    *,
    operation: ReceiveWebhook,
) -> dict[str, str]:
    result = await operation.execute(Input(chunks, signature))
    return {"status": result.status}
