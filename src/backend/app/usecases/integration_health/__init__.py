from app.injection import inject

from .check_billing_connection import CheckBillingConnection, Input


@inject
async def check_billing_connection(*, operation: CheckBillingConnection) -> None:
    await operation.execute(Input())
