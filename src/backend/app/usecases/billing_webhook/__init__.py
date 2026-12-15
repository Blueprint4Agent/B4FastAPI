from collections.abc import AsyncIterable

from app.common.usecase import errors
from app.injection import inject

from .receive import Input, ReceiveWebhook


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
