from fastapi import APIRouter, Request

from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.billing_webhook.receive import Input as ReceiveWebhookInput, ReceiveWebhook

router = APIRouter()


@router.post("/webhook", responses=error_responses(ReceiveWebhook, client_group="Billing"))
@inject
async def billing_webhook(request: Request, *, operation: ReceiveWebhook) -> dict[str, str]:
    return {
        "status": (
            await operation.execute(
                ReceiveWebhookInput(request.stream(), request.headers.get("stripe-signature", ""))
            )
        ).status
    }
