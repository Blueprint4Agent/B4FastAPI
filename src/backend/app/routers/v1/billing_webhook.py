from fastapi import APIRouter, Request

from app.routers.openapi import error_responses
from app.usecases.billing_webhook.receive import receive

router = APIRouter()


@router.post("/webhook", responses=error_responses(receive, client_group="Billing"))
async def billing_webhook(request: Request) -> dict[str, str]:
    return await receive(request.stream(), request.headers.get("stripe-signature", ""))
