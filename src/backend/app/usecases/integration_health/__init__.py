from app.bindings.billing import billing

from .check_billing_connection import CheckBillingConnection, Input


async def check_billing_connection() -> None:
    await CheckBillingConnection(billing).execute(Input())
