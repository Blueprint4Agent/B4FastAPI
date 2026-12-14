from app.bindings.billing import billing
from app.common.usecase import errors
from app.usecases.contracts.billing_catalog import BillingConfigResponse, BillingPlansResponse

from .config import GetConfig, Input as ConfigInput
from .plans import Input as PlansInput, ListPlans


async def config() -> BillingConfigResponse:
    result = await GetConfig(billing).execute(ConfigInput())
    return BillingConfigResponse.model_validate(result.config, from_attributes=True)


@errors("BILLING_UNAVAILABLE", "BILLING_PLAN_UNAVAILABLE")
async def plans() -> BillingPlansResponse:
    result = await ListPlans(billing).execute(PlansInput())
    return BillingPlansResponse.model_validate(result.plans, from_attributes=True)
