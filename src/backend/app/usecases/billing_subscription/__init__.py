from app.bindings.billing import billing
from app.common.usecase import errors
from app.usecases.contracts.billing_subscription import (
    BillingChangeForm,
    BillingCheckoutForm,
    BillingCheckoutStatusResponse,
    BillingSetupResponse,
    BillingSubscriptionResponse,
)

from .change_subscription import ChangeSubscription, Input as ChangeSubscriptionInput
from .checkout_status import GetCheckoutStatus, Input as GetCheckoutStatusInput
from .create_checkout import CreateCheckout, Input as CreateCheckoutInput
from .reconcile_subscriptions import Input as ReconcileInput, ReconcileSubscriptions
from .subscription import GetSubscription, Input as GetSubscriptionInput
from .sync_subscription import Input as SyncSubscriptionInput, SyncSubscription


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
async def subscription(user_id: int) -> BillingSubscriptionResponse:
    data = GetSubscriptionInput(user_id)
    output = await GetSubscription(billing).execute(data)
    return BillingSubscriptionResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
async def sync_subscription(user_id: int) -> BillingSubscriptionResponse:
    data = SyncSubscriptionInput(user_id)
    output = await SyncSubscription(billing).execute(data)
    return BillingSubscriptionResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_CHECKOUT_CONFLICT",
)
async def create_checkout(user_id: int, form: BillingCheckoutForm) -> BillingSetupResponse:
    data = CreateCheckoutInput(user_id, form.plan, form.currency)
    output = await CreateCheckout(billing).execute(data)
    return BillingSetupResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_NOT_FOUND",
)
async def checkout_status(user_id: int, session_id: str) -> BillingCheckoutStatusResponse:
    data = GetCheckoutStatusInput(user_id, session_id)
    output = await GetCheckoutStatus(billing).execute(data)
    return BillingCheckoutStatusResponse.model_validate(output.result, from_attributes=True)


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_CHANGE_CONFLICT",
    "BILLING_NOT_FOUND",
)
async def change_subscription(user_id: int, form: BillingChangeForm) -> BillingSubscriptionResponse:
    data = ChangeSubscriptionInput(user_id, form.plan, form.expected_version, str(form.request_id))
    output = await ChangeSubscription(billing).execute(data)
    return BillingSubscriptionResponse.model_validate(output.result, from_attributes=True)


async def reconcile_subscriptions() -> tuple[int, ...]:
    result = await ReconcileSubscriptions(billing).execute(ReconcileInput())
    return result.failed_user_ids
