from typing import Literal

from fastapi import APIRouter, Depends, Response, status

from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.billing import BillingSetupForm, BillingSetupResponse as BillingSetupResponse
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.billing_portal.create_portal_session import create_portal_session


class BillingPortalForm(BillingSetupForm):
    flow: Literal["overview", "payment_method_update", "customer_update"] = "overview"


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(dependencies=[Depends(no_store)])


@router.post(
    "/portal-sessions",
    response_model=BillingSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(create_portal_session, auth="user", client_group="Billing"),
)
@observe_service("billing.portal")
async def billing_portal(
    form: BillingPortalForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await create_portal_session(current_user.id, str(form.request_id), form.flow)
