from app.common.usecase import errors
from app.injection import inject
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

from .card_setup_status import CardSetupStatus, Input as CardSetupStatusInput
from .create_card_setup import CreateCardSetup, Input as CreateCardSetupInput
from .create_setup import CreateSetup, Input as CreateSetupInput
from .list_payment_methods import Input as ListPaymentMethodsInput, ListPaymentMethods
from .manage_method import Input as ManageMethodInput, ManageMethod
from .profile import GetProfile, Input as GetProfileInput
from .setup_status import Input as SetupStatusInput, SetupStatus
from .update_profile import Input as UpdateProfileInput, UpdateProfile


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_RECONCILIATION_REQUIRED")
@inject
async def create_setup(
    user_id: int, form: BillingSetupForm, *, operation: CreateSetup
) -> BillingSetupResponse:
    data = CreateSetupInput(user_id, str(form.request_id))
    output = await operation.execute(data)
    return BillingSetupResponse.model_validate(output.result, from_attributes=True)


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
@inject
async def setup_status(
    user_id: int, session_id: str, *, operation: SetupStatus
) -> BillingSetupStatusResponse:
    data = SetupStatusInput(user_id, session_id)
    output = await operation.execute(data)
    return BillingSetupStatusResponse.model_validate(output.result, from_attributes=True)


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE")
@inject
async def list_payment_methods(
    user_id: int,
    method_type: str,
    limit: int,
    starting_after: str | None,
    *,
    operation: ListPaymentMethods,
) -> BillingPaymentMethodsResponse:
    data = ListPaymentMethodsInput(user_id, method_type, limit, starting_after)
    output = await operation.execute(data)
    return BillingPaymentMethodsResponse.model_validate(output.result, from_attributes=True)


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_RECONCILIATION_REQUIRED")
@inject
async def profile(user_id: int, *, operation: GetProfile) -> BillingProfileResponse:
    data = GetProfileInput(user_id)
    output = await operation.execute(data)
    return BillingProfileResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
@inject
async def update_profile(
    user_id: int, form: BillingProfileForm, *, operation: UpdateProfile
) -> BillingProfileResponse:
    data = UpdateProfileInput(
        user_id, str(form.request_id), form.email, form.name, form.address.model_dump()
    )
    output = await operation.execute(data)
    return BillingProfileResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_NOT_FOUND",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_METHOD_REQUIRED",
)
@inject
async def manage_method(
    user_id: int, method_id: str, form: BillingMethodForm, *, operation: ManageMethod
) -> BillingProfileResponse:
    data = ManageMethodInput(user_id, method_id, str(form.request_id), form.action)
    output = await operation.execute(data)
    return BillingProfileResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_PLAN_UNAVAILABLE",
)
@inject
async def create_card_setup(
    user_id: int, form: BillingSetupForm, *, operation: CreateCardSetup
) -> BillingCardSetupResponse:
    data = CreateCardSetupInput(user_id, str(form.request_id))
    output = await operation.execute(data)
    return BillingCardSetupResponse.model_validate(output.result, from_attributes=True)


@errors("BILLING_DISABLED", "BILLING_UNAVAILABLE", "BILLING_NOT_FOUND")
@inject
async def card_setup_status(
    user_id: int, intent_id: str, *, operation: CardSetupStatus
) -> BillingCardSetupStatus:
    data = CardSetupStatusInput(user_id, intent_id)
    output = await operation.execute(data)
    return BillingCardSetupStatus.model_validate(output.result, from_attributes=True)
