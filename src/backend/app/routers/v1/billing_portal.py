from typing import Literal

from fastapi import APIRouter, Depends, status

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import BillingSetupForm
from app.routers.common.responses import BillingSetupResponse
from app.usecases.billing_portal.create_portal_session import (
    CreatePortalSession,
    Input as CreatePortalSessionInput,
)


class BillingPortalForm(BillingSetupForm):
    flow: Literal["overview", "payment_method_update", "customer_update"] = "overview"


router = APIRouter(dependencies=[Depends(no_store)])


@router.post(
    "/portal-sessions",
    response_model=BillingSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        "BILLING_DISABLED",
        "BILLING_UNAVAILABLE",
        "BILLING_PLAN_UNAVAILABLE",
        "BILLING_RECONCILIATION_REQUIRED",
        client_group="Billing",
    ),
)
@observe_service("billing.portal")
@inject
async def billing_portal(
    form: BillingPortalForm, current_user: CurrentUser, *, operation: CreatePortalSession
):
    return (
        await operation.execute(
            CreatePortalSessionInput(current_user.id, str(form.request_id), form.flow)
        )
    ).result
