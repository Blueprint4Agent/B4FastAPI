from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer

from app.core.config.settings import SETTINGS
from app.core.error import (
    APIKeyErrorCode,
    APIKeyException,
    AuthErrorCode,
    AuthException,
)
from app.core.object_storage import ObjectStorage
from app.models.user import UserResponse, UserRole, Users
from app.services.api_key import APIKeyService
from app.services.authentication import authenticate_user

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)
api_key_security = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_current_token_user(
    token_auth: Annotated[str | None, Depends(oauth2_scheme)],
) -> UserResponse | None:
    if token_auth is None:
        return None

    token_user = await authenticate_user(token_auth)
    await reject_production_bootstrap(token_user)
    return token_user


async def get_current_session_user(
    user: Annotated[UserResponse | None, Depends(get_current_token_user)],
) -> UserResponse:
    if user is None:
        raise AuthException(code=AuthErrorCode.INVALID_TOKEN)
    return user


async def get_current_api_key(
    api_key: Annotated[str | None, Depends(api_key_security)],
) -> UserResponse | None:
    if api_key is None:
        return None
    return await APIKeyService().authenticate(api_key)


async def get_current_user(
    token_user: Annotated[UserResponse | None, Depends(get_current_token_user)],
    api_key_user: Annotated[UserResponse | None, Depends(get_current_api_key)],
) -> UserResponse:
    if token_user is None and api_key_user is None:
        raise AuthException(
            code=AuthErrorCode.INVALID_TOKEN,
            message="Bearer token or API key is required.",
        )

    if token_user is not None and api_key_user is not None and token_user.id != api_key_user.id:
        raise APIKeyException(code=APIKeyErrorCode.API_KEY_USER_MISMATCH)

    user = token_user or api_key_user
    if api_key_user is not None:
        await reject_production_bootstrap(api_key_user)
    return user


async def reject_production_bootstrap(user: UserResponse) -> None:
    if SETTINGS.APP_MODE == "production" and await Users.has_bootstrap_identity(user.id):
        raise AuthException(code=AuthErrorCode.INSUFFICIENT_ROLE)


def require_roles(*roles: UserRole):
    allowed_roles = {role.value for role in roles}

    async def _role_guard(
        current_user: Annotated[UserResponse, Depends(get_current_user)],
    ) -> UserResponse:
        if current_user.role.value not in allowed_roles:
            raise AuthException(
                code=AuthErrorCode.INSUFFICIENT_ROLE,
                details={
                    "required_roles": sorted(allowed_roles),
                    "current_role": current_user.role.value,
                },
            )
        return current_user

    return _role_guard


async def get_current_admin_user(
    current_user: Annotated[UserResponse, Depends(require_roles(UserRole.ADMIN))],
) -> UserResponse:
    return current_user


async def get_current_directory_user(
    current_user: Annotated[UserResponse, Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))],
) -> UserResponse:
    """Read-only directory permission; does not grant other administrator privileges."""
    return current_user


def get_object_storage(request: Request) -> ObjectStorage:
    """Inject into domain services; never construct SDK clients in routers."""
    return request.app.state.object_storage
