from fastapi import APIRouter, Depends, Response, status

from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import billing_portal as portal
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.billing_portal import BillingPortalForm, BillingSetupResponse


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(route_class=AccountRoute, dependencies=[Depends(no_store)])


@router.post(
    "/portal-sessions", response_model=BillingSetupResponse, status_code=status.HTTP_201_CREATED
)
@errors_from(portal.create_portal_session)
@observe_service("billing.portal")
async def billing_portal(
    form: BillingPortalForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingSetupResponse:
    return await portal.create_portal_session(current_user.id, form)
