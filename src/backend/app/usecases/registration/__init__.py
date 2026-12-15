from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.user.exceptions import InvalidRegistration
from app.usecases.contracts.account import UserResponse

from .register_user import Input as SignupInput, RegisterUser
from .resend_verification_email import Input as ResendInput, ResendVerificationEmail
from .verify_email import Input as VerifyInput, VerifyEmail


@errors("LOGIN_DISABLED", "EMAIL_ALREADY_EXISTS", "SIGNUP_FAILED")
@inject
async def signup(
    data: SignupInput,
    *,
    operation: RegisterUser,
    transactions: Transactions,
    access: AccessSettings,
) -> UserResponse:
    access.require_login()
    result = await transactions.execute(operation, data, integrity_error=InvalidRegistration)
    return UserResponse.model_validate(result)


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND")
@inject
async def verify(
    data: VerifyInput,
    *,
    operation: VerifyEmail,
    transactions: Transactions,
    access: AccessSettings,
) -> UserResponse:
    access.require_email()
    result = await transactions.execute(operation, data)
    return UserResponse.model_validate(result)


@errors("LOGIN_DISABLED")
@inject
async def resend(
    data: ResendInput,
    *,
    operation: ResendVerificationEmail,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    access.require_login()
    if access.email:
        await transactions.execute(operation, data)
