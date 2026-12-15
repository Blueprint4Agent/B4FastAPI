from app.common.usecase import errors
from app.injection import inject
from app.usecases.contracts.billing_catalog import BillingConfigResponse, BillingPlansResponse

from .config import GetConfig, Input as ConfigInput
from .plans import Input as PlansInput, ListPlans


@inject
async def config(*, operation: GetConfig) -> BillingConfigResponse:
    result = await operation.execute(ConfigInput())
    return BillingConfigResponse.model_validate(result.config, from_attributes=True)


@errors("BILLING_UNAVAILABLE", "BILLING_PLAN_UNAVAILABLE")
@inject
async def plans(*, operation: ListPlans) -> BillingPlansResponse:
    result = await operation.execute(PlansInput())
    return BillingPlansResponse.model_validate(result.plans, from_attributes=True)
