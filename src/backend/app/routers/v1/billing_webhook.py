from fastapi import APIRouter, Request

from app.http.dependencies.billing import webhook_signature
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.billing_webhook.receive import Input as ReceiveWebhookInput, ReceiveWebhook

router = APIRouter()


@router.post(
    "/webhook",
    responses=error_responses(
        "BILLING_WEBHOOK_INVALID",
        "BILLING_WEBHOOK_UNAVAILABLE",
        "BILLING_DISABLED",
        "BILLING_UNAVAILABLE",
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_NOT_FOUND",
        client_group="Billing",
    ),
)
@inject
async def billing_webhook(request: Request, *, operation: ReceiveWebhook) -> dict[str, str]:
    return {
        "status": (
            await operation.execute(
                ReceiveWebhookInput(request.stream(), webhook_signature(request))
            )
        ).status
    }
