from app.bindings.access import access_policy, authorization, credentials, identities, keys, users
from app.bindings.session import session
from app.common.providers.database import transactions
from app.common.usecase import errors
from app.usecases.contracts.account import UserResponse

from .authenticate_api_key import AuthenticateAPIKey, Input as KeyInput
from .authenticate_user import AuthenticateUser, Input as BearerInput
from .authorize_account import AuthorizeAccount, Input as AccountInput
from .authorize_user import AuthorizeUser, Input as PermissionInput
from .verify_credential_owners import Input as OwnersInput, VerifyCredentialOwners


@errors("INVALID_TOKEN", "USER_NOT_FOUND", "INSUFFICIENT_ROLE")
async def bearer(token: str) -> UserResponse:
    result = await transactions.execute(
        AuthenticateUser(session, users, credentials, identities), BearerInput(token)
    )
    await authorize_account(result.id)
    return UserResponse.model_validate(result)


@errors("API_KEY_INVALID", "USER_NOT_FOUND")
async def api_key(raw: str) -> UserResponse:
    result = await transactions.execute(
        AuthenticateAPIKey(keys, users, credentials, identities), KeyInput(raw)
    )
    return UserResponse.model_validate(result)


async def authorize_account(user_id: int) -> None:
    if access_policy().requires_bootstrap_check:
        await transactions.execute(
            AuthorizeAccount(identities, authorization), AccountInput(user_id)
        )


@errors("API_KEY_USER_MISMATCH")
async def verify_owners(token_user_id: int, api_key_user_id: int) -> None:
    await VerifyCredentialOwners(authorization).execute(OwnersInput(token_user_id, api_key_user_id))


@errors("INSUFFICIENT_ROLE")
async def authorize(role: str, permission: str) -> None:
    await AuthorizeUser(authorization).execute(PermissionInput(role, permission))


def require_principal(*, present: bool, session_only: bool = False) -> None:
    authorization.require_principal(present=present, session_only=session_only)
