from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import billing_account
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.billing_account import (
    BillingCardSetupResponse,
    BillingCardSetupStatus,
    BillingMethodForm,
    BillingPaymentMethodsResponse,
    BillingProfileForm,
    BillingProfileResponse,
    BillingSetupForm,
    BillingSetupResponse,
    BillingSetupStatusResponse,
)


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(route_class=AccountRoute, dependencies=[Depends(no_store)])


@router.post(
    "/setup-sessions", response_model=BillingSetupResponse, status_code=status.HTTP_201_CREATED
)
@errors_from(billing_account.create_setup)
@observe_service("billing.create_setup")
async def create_setup(
    form: BillingSetupForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingSetupResponse:
    return await billing_account.create_setup(current_user.id, form)


@router.get("/setup-sessions/{session_id}", response_model=BillingSetupStatusResponse)
@errors_from(billing_account.setup_status)
@observe_service("billing.setup_status")
async def setup_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
) -> BillingSetupStatusResponse:
    return await billing_account.setup_status(current_user.id, session_id)


@router.get("/payment-methods", response_model=BillingPaymentMethodsResponse)
@errors_from(billing_account.list_payment_methods)
@observe_service("billing.list_payment_methods")
async def list_payment_methods(
    method_type: Literal["card", "link"] = "card",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    starting_after: Annotated[
        str | None, Query(pattern=r"^pm_[A-Za-z0-9]+$", max_length=255)
    ] = None,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingPaymentMethodsResponse:
    return await billing_account.list_payment_methods(
        current_user.id, method_type, limit, starting_after
    )


@router.get("/profile", response_model=BillingProfileResponse)
@errors_from(billing_account.profile)
@observe_service("billing.profile")
async def billing_profile(
    current_user: UserResponse = Depends(get_current_user),
) -> BillingProfileResponse:
    return await billing_account.profile(current_user.id)


@router.put("/profile", response_model=BillingProfileResponse)
@errors_from(billing_account.update_profile)
@observe_service("billing.update_profile")
async def update_billing_profile(
    form: BillingProfileForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingProfileResponse:
    return await billing_account.update_profile(current_user.id, form)


@router.post("/payment-methods/{method_id}", response_model=BillingProfileResponse)
@errors_from(billing_account.manage_method)
@observe_service("billing.manage_method")
async def manage_billing_method(
    method_id: Annotated[str, Path(pattern=r"^pm_[A-Za-z0-9]+$", max_length=255)],
    form: BillingMethodForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingProfileResponse:
    return await billing_account.manage_method(current_user.id, method_id, form)


@router.post(
    "/card-setups", response_model=BillingCardSetupResponse, status_code=status.HTTP_201_CREATED
)
@errors_from(billing_account.create_card_setup)
@observe_service("billing.create_card_setup")
async def create_card_setup(
    form: BillingSetupForm,
    current_user: UserResponse = Depends(get_current_user),
) -> BillingCardSetupResponse:
    return await billing_account.create_card_setup(current_user.id, form)


@router.get("/card-setups/{intent_id}", response_model=BillingCardSetupStatus)
@errors_from(billing_account.card_setup_status)
@observe_service("billing.card_setup_status")
async def card_setup_status(
    intent_id: Annotated[str, Path(pattern=r"^seti_[A-Za-z0-9]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
) -> BillingCardSetupStatus:
    return await billing_account.card_setup_status(current_user.id, intent_id)
