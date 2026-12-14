from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer

from app.infrastructure.object_storage.base import ObjectStorage
from app.routers.error_contracts import errors_from
from app.usecases import request_access
from app.usecases.contracts.account import UserResponse

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)
api_key_security = APIKeyHeader(name="X-API-Key", auto_error=False)


@errors_from(request_access.bearer)
async def get_current_token_user(
    token_auth: Annotated[str | None, Depends(oauth2_scheme)],
) -> UserResponse | None:
    if token_auth is None:
        return None

    return await request_access.bearer(token_auth)


async def get_current_session_user(
    user: Annotated[UserResponse | None, Depends(get_current_token_user)],
) -> UserResponse:
    request_access.require_principal(present=user is not None, session_only=True)
    return user


@errors_from(request_access.api_key)
async def get_current_api_key(
    api_key: Annotated[str | None, Depends(api_key_security)],
) -> UserResponse | None:
    if api_key is None:
        return None
    return await request_access.api_key(api_key)


@errors_from(request_access.verify_owners)
async def get_current_user(
    token_user: Annotated[UserResponse | None, Depends(get_current_token_user)],
    api_key_user: Annotated[UserResponse | None, Depends(get_current_api_key)],
) -> UserResponse:
    request_access.require_principal(present=token_user is not None or api_key_user is not None)

    if token_user is not None and api_key_user is not None:
        await request_access.verify_owners(
            token_user_id=token_user.id, api_key_user_id=api_key_user.id
        )

    user = token_user or api_key_user
    if api_key_user is not None:
        await request_access.authorize_account(api_key_user.id)
    return user


@errors_from(request_access.authorize)
async def get_current_admin_user(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    await request_access.authorize(role=current_user.role.value, permission="admin_access")
    return current_user


@errors_from(request_access.authorize)
async def get_current_directory_user(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    await request_access.authorize(role=current_user.role.value, permission="directory_read")
    return current_user


def get_object_storage(request: Request) -> ObjectStorage:
    """Inject into domain services; never construct SDK clients in routers."""
    return request.app.state.object_storage


StorageDependency = Annotated[ObjectStorage, Depends(get_object_storage)]
