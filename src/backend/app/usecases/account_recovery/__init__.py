from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings

from .request_password_reset import Input as RequestInput, RequestPasswordReset
from .reset_password import Input as ResetInput, ResetPassword


@errors("LOGIN_DISABLED", "EMAIL_DISABLED")
@inject
async def request_reset(
    data: RequestInput,
    *,
    operation: RequestPasswordReset,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    access.require_email()
    await transactions.execute(operation, data)


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND")
@inject
async def reset(
    data: ResetInput,
    *,
    operation: ResetPassword,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    access.require_email()
    await transactions.execute(operation, data)
