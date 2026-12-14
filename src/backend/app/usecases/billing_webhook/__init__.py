from collections.abc import AsyncIterable

from app.bindings.access import access_policy, accounts
from app.bindings.billing import billing
from app.bindings.inbox import inbox
from app.bindings.notifications import notifications
from app.common.usecase import errors

from .receive import Input, ReceiveWebhook


@errors(
    "BILLING_WEBHOOK_INVALID",
    "BILLING_WEBHOOK_UNAVAILABLE",
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
async def receive(chunks: AsyncIterable[bytes], signature: str) -> dict[str, str]:
    mail = notifications() if access_policy().email else None
    result = await ReceiveWebhook(billing, accounts, inbox(), mail).execute(
        Input(chunks, signature)
    )
    return {"status": result.status}
