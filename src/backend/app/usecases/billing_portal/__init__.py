from app.common.usecase import errors
from app.injection import inject
from app.usecases.contracts.billing_portal import BillingPortalForm, BillingSetupResponse

from .create_portal_session import CreatePortalSession, Input as CreatePortalSessionInput


@errors(
    "BILLING_DISABLED",
    "BILLING_UNAVAILABLE",
    "BILLING_PLAN_UNAVAILABLE",
    "BILLING_RECONCILIATION_REQUIRED",
)
@inject
async def create_portal_session(
    user_id: int, form: BillingPortalForm, *, operation: CreatePortalSession
) -> BillingSetupResponse:
    data = CreatePortalSessionInput(user_id, str(form.request_id), form.flow)
    output = await operation.execute(data)
    return BillingSetupResponse.model_validate(output.result, from_attributes=True)
