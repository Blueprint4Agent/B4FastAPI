from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings, AuthorizationModule
from app.usecases.contracts.account import UserResponse

from .authenticate_api_key import AuthenticateAPIKey, Input as KeyInput
from .authenticate_user import AuthenticateUser, Input as BearerInput
from .authorize_account import AuthorizeAccount, Input as AccountInput
from .authorize_user import AuthorizeUser, Input as PermissionInput
from .verify_credential_owners import Input as OwnersInput, VerifyCredentialOwners


@errors("INVALID_TOKEN", "USER_NOT_FOUND", "INSUFFICIENT_ROLE")
@inject
async def bearer(
    token: str, *, operation: AuthenticateUser, transactions: Transactions
) -> UserResponse:
    result = await transactions.execute(operation, BearerInput(token))
    await authorize_account(result.id)
    return UserResponse.model_validate(result)


@errors("API_KEY_INVALID", "USER_NOT_FOUND")
@inject
async def api_key(
    raw: str, *, operation: AuthenticateAPIKey, transactions: Transactions
) -> UserResponse:
    result = await transactions.execute(operation, KeyInput(raw))
    return UserResponse.model_validate(result)


@inject
async def authorize_account(
    user_id: int,
    *,
    operation: AuthorizeAccount,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    if access.requires_bootstrap_check:
        await transactions.execute(operation, AccountInput(user_id))


@errors("API_KEY_USER_MISMATCH")
@inject
async def verify_owners(
    token_user_id: int, api_key_user_id: int, *, operation: VerifyCredentialOwners
) -> None:
    await operation.execute(OwnersInput(token_user_id, api_key_user_id))


@errors("INSUFFICIENT_ROLE")
@inject
async def authorize(role: str, permission: str, *, operation: AuthorizeUser) -> None:
    await operation.execute(PermissionInput(role, permission))


@inject
def require_principal(
    *, present: bool, session_only: bool = False, authorization: AuthorizationModule
) -> None:
    authorization.require_principal(present=present, session_only=session_only)
