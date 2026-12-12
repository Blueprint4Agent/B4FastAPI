"""Composition root for the three modular authentication operations."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta

from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import DomainError
from app.core.cache.redis import RedisManager
from app.core.config.settings import SETTINGS
from app.core.db.session import get_db
from app.core.error import AuthErrorCode, AuthException
from app.core.mail.queue import MAIL_QUEUE_SERVICE
from app.infrastructure.transaction import TransactionExecutor
from app.modules.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.credential.infrastructure.repository import SqlCredentialRepository
from app.modules.credential.module import CredentialModuleImpl
from app.modules.identity.infrastructure.repository import SqlIdentityRepository
from app.modules.identity.module import IdentityModuleImpl
from app.modules.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.inbox.module import InboxModuleImpl
from app.modules.login_attempt.infrastructure.repository import RedisLoginAttemptRepository
from app.modules.login_attempt.module import LoginAttemptModuleImpl
from app.modules.notification.infrastructure.publisher import QueuedMailPublisher
from app.modules.notification.module import NotificationModuleImpl
from app.modules.session.infrastructure.repository import RedisSessionRepository
from app.modules.session.infrastructure.token_provider import JwtTokenProvider
from app.modules.session.module import SessionModuleImpl
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.module import UserModuleImpl
from app.modules.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.verification.module import VerificationModuleImpl
from app.usecases import change_password, login, register_user


@dataclass(frozen=True)
class AuthScope:
    db: AsyncSession
    redis: Redis

    def user(self, *, for_change: bool = False) -> UserModuleImpl:
        return UserModuleImpl(SqlUserRepository(self.db, for_change=for_change))

    def credential(self) -> CredentialModuleImpl:
        return CredentialModuleImpl(SqlCredentialRepository(self.db), StoredPasswordHasher())

    def identity(self) -> IdentityModuleImpl:
        return IdentityModuleImpl(SqlIdentityRepository(self.db))

    def session(self) -> SessionModuleImpl:
        return SessionModuleImpl(
            RedisSessionRepository(self.redis, SETTINGS.REFRESH_TOKEN_EXPIRE_DAYS),
            JwtTokenProvider(
                SETTINGS.SECRET_KEY,
                SETTINGS.ALGORITHM,
                timedelta(minutes=SETTINGS.ACCESS_TOKEN_EXPIRE_MINUTES),
            ),
        )

    def verification(self) -> VerificationModuleImpl:
        return VerificationModuleImpl(
            RedisVerificationRepository(
                self.redis, SETTINGS.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
            )
        )


@asynccontextmanager
async def auth_scope() -> AsyncIterator[AuthScope]:
    try:
        async with get_db() as db:
            yield AuthScope(db, await RedisManager.get_client())
    except DomainError as error:
        raise AuthException(AuthErrorCode[error.code], details=error.details) from error


async def signup(data: register_user.Input) -> register_user.Output:
    async with auth_scope() as scope:
        operation = register_user.RegisterUser(
            scope.user(),
            scope.credential(),
            scope.identity(),
            InboxModuleImpl(SqlInboxRepository(scope.db), SETTINGS.EMAIL_BRAND_NAME),
            scope.verification(),
            NotificationModuleImpl(QueuedMailPublisher(MAIL_QUEUE_SERVICE, SETTINGS.APP_BASE_URL)),
        )
        try:
            return await TransactionExecutor(scope.db).run(operation, data)
        except IntegrityError as error:
            raise AuthException(AuthErrorCode.SIGNUP_FAILED) from error


async def sign_in(data: login.Input) -> login.Output:
    async with auth_scope() as scope:
        attempts = LoginAttemptModuleImpl(
            RedisLoginAttemptRepository(scope.redis, SETTINGS.LOGIN_LOCKED_MINUTES),
            SETTINGS.LOGIN_FAILED_LIMIT,
        )
        operation = login.Login(
            scope.user(), scope.credential(), scope.identity(), attempts, scope.session()
        )
        return await TransactionExecutor(scope.db).run(operation, data)


async def change(data: change_password.Input) -> change_password.Output:
    async with auth_scope() as scope:
        operation = change_password.ChangePassword(
            scope.user(for_change=True), scope.credential(), scope.verification(), scope.session()
        )
        return await TransactionExecutor(scope.db).run(operation, data)
