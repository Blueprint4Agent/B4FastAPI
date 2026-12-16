from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.http.dependencies.billing import WEBHOOK_REQUEST, webhook_signature
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.billing_webhook.receive import Input as ReceiveWebhookInput, ReceiveWebhook


class BillingWebhookResponse(BaseModel):
    status: str


router = APIRouter()


@router.post(
    "/webhook",
    response_model=BillingWebhookResponse,
    openapi_extra=WEBHOOK_REQUEST,
    responses=error_responses(
        "BILLING_WEBHOOK_INVALID",
        "BILLING_WEBHOOK_UNAVAILABLE",
        "BILLING_DISABLED",
        "BILLING_UNAVAILABLE",
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_NOT_FOUND",
    ),
)
@inject
async def billing_webhook(request: Request, *, operation: ReceiveWebhook) -> BillingWebhookResponse:
    result = await operation.execute(
        ReceiveWebhookInput(request.stream(), webhook_signature(request))
    )
    return BillingWebhookResponse(status=result.status)
