from fastapi import APIRouter, Depends, Response

from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import billing_catalog
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.billing_catalog import BillingConfigResponse, BillingPlansResponse

router = APIRouter(route_class=AccountRoute)


@router.get("/config", response_model=BillingConfigResponse)
async def billing_config(
    response: Response, current_user: UserResponse = Depends(get_current_user)
) -> BillingConfigResponse:
    response.headers["Cache-Control"] = "no-store"
    return await billing_catalog.config()


@router.get("/plans", response_model=BillingPlansResponse)
@errors_from(billing_catalog.plans)
@observe_service("billing.plans")
async def plans(
    response: Response, current_user: UserResponse = Depends(get_current_user)
) -> BillingPlansResponse:
    response.headers["Cache-Control"] = "no-store"
    return await billing_catalog.plans()
