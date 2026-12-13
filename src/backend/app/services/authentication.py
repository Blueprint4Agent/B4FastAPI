"""Authenticate bearer tokens and authorize authenticated users."""

from app.common.database import transactions
from app.common.redis import redis_manager
from app.core.config.settings import SETTINGS
from app.models.user import UserResponse
from app.modules.authorization.module import AuthorizationModuleImpl
from app.modules.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.credential.infrastructure.repository import SqlCredentialRepository
from app.modules.credential.module import CredentialModuleImpl
from app.modules.identity.infrastructure.repository import SqlIdentityRepository
from app.modules.identity.module import IdentityModuleImpl
from app.modules.session.infrastructure.repository import RedisSessionRepository
from app.modules.session.infrastructure.token_provider import tokens
from app.modules.session.module import SessionModuleImpl
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.module import UserModuleImpl
from app.usecases.authenticate_user import AuthenticateUser, Input
from app.usecases.authorize_account import AuthorizeAccount, Input as AccountInput
from app.usecases.authorize_user import AuthorizeUser, Input as AuthorizationInput
from app.usecases.verify_credential_owners import (
    Input as CredentialOwnersInput,
    VerifyCredentialOwners,
)


async def authenticate_user(access_token: str) -> UserResponse:
    operation = AuthenticateUser(
        session=SessionModuleImpl(
            RedisSessionRepository(redis_manager.get_client, SETTINGS.REFRESH_TOKEN_EXPIRE_DAYS),
            tokens,
        ),
        user=UserModuleImpl(SqlUserRepository(transactions.current_session)),
        credential=CredentialModuleImpl(
            SqlCredentialRepository(transactions.current_session), StoredPasswordHasher()
        ),
        identity=IdentityModuleImpl(SqlIdentityRepository(transactions.current_session)),
    )
    result = await transactions.execute(operation, Input(access_token))
    return UserResponse.model_validate(result)


async def authorize_user(role: str, permission: str) -> None:
    operation = AuthorizeUser(AuthorizationModuleImpl())
    await operation.execute(AuthorizationInput(role=role, permission=permission))


async def verify_credential_owners(token_user_id: int, api_key_user_id: int) -> None:
    operation = VerifyCredentialOwners(AuthorizationModuleImpl())
    await operation.execute(CredentialOwnersInput(token_user_id, api_key_user_id))


async def authorize_account(user_id: int) -> None:
    authorization = AuthorizationModuleImpl()
    if not authorization.requires_bootstrap_check(SETTINGS.APP_MODE):
        return
    operation = AuthorizeAccount(
        identity=IdentityModuleImpl(SqlIdentityRepository(transactions.current_session)),
        authorization=authorization,
    )
    await transactions.execute(operation, AccountInput(user_id=user_id))
