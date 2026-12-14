from app.bindings.access import access_policy, credentials, identities, users, users_for_change
from app.bindings.notifications import notifications, verification
from app.bindings.session import session
from app.common.providers.database import transactions
from app.common.usecase import errors

from .request_password_reset import Input as RequestInput, RequestPasswordReset
from .reset_password import Input as ResetInput, ResetPassword


@errors("LOGIN_DISABLED", "EMAIL_DISABLED")
async def request_reset(data: RequestInput) -> None:
    access_policy().require_email()
    await transactions.execute(
        RequestPasswordReset(identities, users, verification, notifications()), data
    )


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND")
async def reset(data: ResetInput) -> None:
    access_policy().require_email()
    await transactions.execute(
        ResetPassword(users_for_change, credentials, verification, session), data
    )
