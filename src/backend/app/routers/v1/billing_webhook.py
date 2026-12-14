from fastapi import APIRouter, Request

from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import billing_webhook as webhook

router = APIRouter(route_class=AccountRoute)


@router.post("/webhook")
@errors_from(webhook.receive)
async def billing_webhook(request: Request) -> dict[str, str]:
    return await webhook.receive(request.stream(), request.headers.get("stripe-signature", ""))
