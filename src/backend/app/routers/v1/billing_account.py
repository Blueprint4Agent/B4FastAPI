from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, status
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.http.dependencies.authentication import CurrentUser
from app.http.dependencies.cache import no_store
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import BillingSetupForm, EmailInput
from app.routers.common.responses import BillingSetupResponse
from app.usecases.billing_account.card_setup_status import (
    CardSetupStatus,
    Input as CardSetupStatusInput,
)
from app.usecases.billing_account.create_card_setup import (
    CreateCardSetup,
    Input as CreateCardSetupInput,
)
from app.usecases.billing_account.create_setup import CreateSetup, Input as CreateSetupInput
from app.usecases.billing_account.list_payment_methods import (
    Input as ListPaymentMethodsInput,
    ListPaymentMethods,
)
from app.usecases.billing_account.manage_method import Input as ManageMethodInput, ManageMethod
from app.usecases.billing_account.profile import GetProfile, Input as GetProfileInput
from app.usecases.billing_account.setup_status import Input as SetupStatusInput, SetupStatus
from app.usecases.billing_account.update_profile import Input as UpdateProfileInput, UpdateProfile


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
    email: Annotated[EmailInput, BeforeValidator(lambda v: v.strip() if isinstance(v, str) else v)]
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


BILLING_ERRORS = ("BILLING_DISABLED", "BILLING_UNAVAILABLE")

router = APIRouter(dependencies=[Depends(no_store)])


@router.post(
    "/setup-sessions",
    response_model=BillingSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        *BILLING_ERRORS, "BILLING_RECONCILIATION_REQUIRED", client_group="Billing"
    ),
)
@observe_service("billing.create_setup")
@inject
async def create_setup(
    form: BillingSetupForm, current_user: CurrentUser, *, operation: CreateSetup
):
    return (await operation.execute(CreateSetupInput(current_user.id, str(form.request_id)))).result


@router.get(
    "/setup-sessions/{session_id}",
    response_model=BillingSetupStatusResponse,
    responses=error_responses(*BILLING_ERRORS, "BILLING_NOT_FOUND", client_group="Billing"),
)
@observe_service("billing.setup_status")
@inject
async def setup_status(
    session_id: Annotated[str, Path(pattern=r"^cs_[A-Za-z0-9_]+$", max_length=255)],
    current_user: CurrentUser,
    *,
    operation: SetupStatus,
):
    return (await operation.execute(SetupStatusInput(current_user.id, session_id))).result


@router.get(
    "/payment-methods",
    response_model=BillingPaymentMethodsResponse,
    responses=error_responses(*BILLING_ERRORS, client_group="Billing"),
)
@observe_service("billing.list_payment_methods")
@inject
async def list_payment_methods(
    current_user: CurrentUser,
    method_type: Literal["card", "link"] = "card",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    starting_after: Annotated[
        str | None, Query(pattern=r"^pm_[A-Za-z0-9]+$", max_length=255)
    ] = None,
    *,
    operation: ListPaymentMethods,
):
    return (
        await operation.execute(
            ListPaymentMethodsInput(current_user.id, method_type, limit, starting_after)
        )
    ).result


@router.get(
    "/profile",
    response_model=BillingProfileResponse,
    responses=error_responses(
        *BILLING_ERRORS, "BILLING_RECONCILIATION_REQUIRED", client_group="Billing"
    ),
)
@observe_service("billing.profile")
@inject
async def billing_profile(current_user: CurrentUser, *, operation: GetProfile):
    return (await operation.execute(GetProfileInput(current_user.id))).result


@router.put(
    "/profile",
    response_model=BillingProfileResponse,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_NOT_FOUND",
        client_group="Billing",
    ),
)
@observe_service("billing.update_profile")
@inject
async def update_billing_profile(
    form: BillingProfileForm, current_user: CurrentUser, *, operation: UpdateProfile
):
    return (
        await operation.execute(
            UpdateProfileInput(
                current_user.id,
                str(form.request_id),
                form.email,
                form.name,
                form.address.model_dump(),
            )
        )
    ).result


@router.post(
    "/payment-methods/{method_id}",
    response_model=BillingProfileResponse,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_NOT_FOUND",
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_METHOD_REQUIRED",
        client_group="Billing",
    ),
)
@observe_service("billing.manage_method")
@inject
async def manage_billing_method(
    method_id: Annotated[str, Path(pattern=r"^pm_[A-Za-z0-9]+$", max_length=255)],
    form: BillingMethodForm,
    current_user: CurrentUser,
    *,
    operation: ManageMethod,
):
    return (
        await operation.execute(
            ManageMethodInput(current_user.id, method_id, str(form.request_id), form.action)
        )
    ).result


@router.post(
    "/card-setups",
    response_model=BillingCardSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        *BILLING_ERRORS,
        "BILLING_RECONCILIATION_REQUIRED",
        "BILLING_PLAN_UNAVAILABLE",
        client_group="Billing",
    ),
)
@observe_service("billing.create_card_setup")
@inject
async def create_card_setup(
    form: BillingSetupForm, current_user: CurrentUser, *, operation: CreateCardSetup
):
    return (
        await operation.execute(CreateCardSetupInput(current_user.id, str(form.request_id)))
    ).result


@router.get(
    "/card-setups/{intent_id}",
    response_model=BillingCardSetupStatus,
    responses=error_responses(*BILLING_ERRORS, "BILLING_NOT_FOUND", client_group="Billing"),
)
@observe_service("billing.card_setup_status")
@inject
async def card_setup_status(
    intent_id: Annotated[str, Path(pattern=r"^seti_[A-Za-z0-9]+$", max_length=255)],
    current_user: CurrentUser,
    *,
    operation: CardSetupStatus,
):
    return (await operation.execute(CardSetupStatusInput(current_user.id, intent_id))).result
