from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer

from app.routers.account import UserResponse
from app.usecases.request_access.authenticate_api_key import api_key as api_key_action
from app.usecases.request_access.authenticate_user import bearer
from app.usecases.request_access.authorize_account import authorize_account
from app.usecases.request_access.authorize_user import authorize, require_principal
from app.usecases.request_access.verify_credential_owners import verify_owners

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)
api_key_security = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_current_token_user(
    token_auth: Annotated[str | None, Depends(oauth2_scheme)],
) -> UserResponse | None:
    if token_auth is None:
        return None

    return UserResponse.model_validate(await bearer(token_auth))


async def get_current_session_user(
    user: Annotated[UserResponse | None, Depends(get_current_token_user)],
) -> UserResponse:
    require_principal(present=user is not None, session_only=True)
    return user


async def get_current_api_key(
    api_key: Annotated[str | None, Depends(api_key_security)],
) -> UserResponse | None:
    if api_key is None:
        return None
    return UserResponse.model_validate(await api_key_action(api_key))


async def get_current_user(
    token_user: Annotated[UserResponse | None, Depends(get_current_token_user)],
    api_key_user: Annotated[UserResponse | None, Depends(get_current_api_key)],
) -> UserResponse:
    require_principal(present=token_user is not None or api_key_user is not None)

    if token_user is not None and api_key_user is not None:
        await verify_owners(token_user_id=token_user.id, api_key_user_id=api_key_user.id)

    user = token_user or api_key_user
    if api_key_user is not None:
        await authorize_account(api_key_user.id)
    return user


async def get_current_admin_user(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    await authorize(role=current_user.role.value, permission="admin_access")
    return current_user


async def get_current_directory_user(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    await authorize(role=current_user.role.value, permission="directory_read")
    return current_user
