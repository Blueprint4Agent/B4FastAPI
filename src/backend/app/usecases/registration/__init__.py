from app.bindings.access import access_policy, credentials, identities, users
from app.bindings.inbox import inbox
from app.bindings.notifications import notifications, verification
from app.common.providers.database import transactions
from app.common.usecase import errors
from app.modules.user.exceptions import InvalidRegistration
from app.usecases.contracts.account import UserResponse

from .register_user import Input as SignupInput, RegisterUser
from .resend_verification_email import Input as ResendInput, ResendVerificationEmail
from .verify_email import Input as VerifyInput, VerifyEmail


@errors("LOGIN_DISABLED", "EMAIL_ALREADY_EXISTS", "SIGNUP_FAILED")
async def signup(data: SignupInput) -> UserResponse:
    access = access_policy()
    access.require_login()
    operation = RegisterUser(
        users,
        credentials,
        identities,
        inbox(),
        verification,
        notifications(),
        verification_required=access.email,
    )
    result = await transactions.execute(operation, data, integrity_error=InvalidRegistration)
    return UserResponse.model_validate(result)


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND")
async def verify(data: VerifyInput) -> UserResponse:
    access_policy().require_email()
    result = await transactions.execute(VerifyEmail(users, verification, notifications()), data)
    return UserResponse.model_validate(result)


@errors("LOGIN_DISABLED")
async def resend(data: ResendInput) -> None:
    access = access_policy()
    access.require_login()
    if access.email:
        await transactions.execute(
            ResendVerificationEmail(identities, users, verification, notifications()), data
        )
