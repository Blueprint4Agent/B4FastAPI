from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.billing import BillingSetupForm, BillingSetupResponse
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.billing_account.card_setup_status import (
    card_setup_status as card_setup_status_action,
)
from app.usecases.billing_account.create_card_setup import (
    create_card_setup as create_card_setup_action,
)
from app.usecases.billing_account.create_setup import create_setup as create_setup_action
from app.usecases.billing_account.list_payment_methods import (
    list_payment_methods as list_payment_methods_action,
)
from app.usecases.billing_account.manage_method import manage_method
from app.usecases.billing_account.profile import profile
from app.usecases.billing_account.setup_status import setup_status as setup_status_action
from app.usecases.billing_account.update_profile import update_profile


class BillingSetupStatusResponse(BaseModel):
    id: str
    status: Literal["open", "complete", "expired"]
    registered: bool


class BillingPaymentMethodResponse(BaseModel):
    id: str
    type: Literal["card", "link"]
    brand: str | None = None
    last4: str | None = None
    exp_month: int | None = None
    exp_year: int | None = None


class BillingPaymentMethodsResponse(BaseModel):
    items: list[BillingPaymentMethodResponse]
    has_more: bool
    next_cursor: str | None = None


class BillingAddress(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    country: str = Field(default="", pattern=r"^([A-Z]{2})?$", max_length=2)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    line1: str = Field(default="", max_length=200)
    line2: str = Field(default="", max_length=200)
    postal_code: str = Field(default="", max_length=20)


class BillingProfileForm(BillingSetupForm):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=255)
    name: str = Field(min_length=1, max_length=150)
    address: BillingAddress


class BillingMethodForm(BillingSetupForm):
    action: Literal["default", "remove"]


class BillingCardSetupResponse(BaseModel):
    id: str
    client_secret: str


class BillingCardSetupStatus(BaseModel):
    registered: bool


class BillingProfileResponse(BaseModel):
    email: str | None = None
    name: str | None = None
    address: list[str] = Field(default_factory=list)
    address_fields: BillingAddress = Field(default_factory=BillingAddress)
    default_payment_method: str | None = None
    portal_enabled: bool = False


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(dependencies=[Depends(no_store)])


@router.post(
    "/setup-sessions",
    response_model=BillingSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(create_setup_action, auth="user", client_group="Billing"),
)
@observe_service("billing.create_setup")
async def create_setup(
    form: BillingSetupForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await create_setup_action(current_user.id, str(form.request_id))


@router.get(
    "/setup-sessions/{session_id}",
    response_model=BillingSetupStatusResponse,
    responses=error_responses(setup_status_action, auth="user", client_group="Billing"),
)
@observe_service("billing.setup_status")
async def setup_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
):
    return await setup_status_action(current_user.id, session_id)


@router.get(
    "/payment-methods",
    response_model=BillingPaymentMethodsResponse,
    responses=error_responses(list_payment_methods_action, auth="user", client_group="Billing"),
)
@observe_service("billing.list_payment_methods")
async def list_payment_methods(
    method_type: Literal["card", "link"] = "card",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    starting_after: Annotated[
        str | None, Query(pattern=r"^pm_[A-Za-z0-9]+$", max_length=255)
    ] = None,
    current_user: UserResponse = Depends(get_current_user),
):
    return await list_payment_methods_action(current_user.id, method_type, limit, starting_after)


@router.get(
    "/profile",
    response_model=BillingProfileResponse,
    responses=error_responses(profile, auth="user", client_group="Billing"),
)
@observe_service("billing.profile")
async def billing_profile(
    current_user: UserResponse = Depends(get_current_user),
):
    return await profile(current_user.id)


@router.put(
    "/profile",
    response_model=BillingProfileResponse,
    responses=error_responses(update_profile, auth="user", client_group="Billing"),
)
@observe_service("billing.update_profile")
async def update_billing_profile(
    form: BillingProfileForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await update_profile(
        current_user.id, str(form.request_id), form.email, form.name, form.address.model_dump()
    )


@router.post(
    "/payment-methods/{method_id}",
    response_model=BillingProfileResponse,
    responses=error_responses(manage_method, auth="user", client_group="Billing"),
)
@observe_service("billing.manage_method")
async def manage_billing_method(
    method_id: Annotated[str, Path(pattern=r"^pm_[A-Za-z0-9]+$", max_length=255)],
    form: BillingMethodForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await manage_method(current_user.id, method_id, str(form.request_id), form.action)


@router.post(
    "/card-setups",
    response_model=BillingCardSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(create_card_setup_action, auth="user", client_group="Billing"),
)
@observe_service("billing.create_card_setup")
async def create_card_setup(
    form: BillingSetupForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await create_card_setup_action(current_user.id, str(form.request_id))


@router.get(
    "/card-setups/{intent_id}",
    response_model=BillingCardSetupStatus,
    responses=error_responses(card_setup_status_action, auth="user", client_group="Billing"),
)
@observe_service("billing.card_setup_status")
async def card_setup_status(
    intent_id: Annotated[str, Path(pattern=r"^seti_[A-Za-z0-9]+$", max_length=255)],
    current_user: UserResponse = Depends(get_current_user),
):
    return await card_setup_status_action(current_user.id, intent_id)
