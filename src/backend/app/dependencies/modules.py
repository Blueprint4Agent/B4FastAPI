"""Construct module contracts from shared resources. No workflow execution."""

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.dependencies import redis_manager
from app.core.config.settings import SETTINGS
from app.core.mail.queue import MAIL_QUEUE_SERVICE
from app.modules.credential.infrastructure.password_hasher import StoredPasswordHasher
from app.modules.credential.infrastructure.repository import SqlCredentialRepository
from app.modules.credential.interface import CredentialModule
from app.modules.credential.module import CredentialModuleImpl
from app.modules.identity.infrastructure.repository import SqlIdentityRepository
from app.modules.identity.interface import IdentityModule
from app.modules.identity.module import IdentityModuleImpl
from app.modules.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.inbox.interface import InboxModule
from app.modules.inbox.module import InboxModuleImpl
from app.modules.login_attempt.infrastructure.repository import RedisLoginAttemptRepository
from app.modules.login_attempt.interface import LoginAttemptModule
from app.modules.login_attempt.module import LoginAttemptModuleImpl
from app.modules.notification.infrastructure.publisher import QueuedMailPublisher
from app.modules.notification.interface import NotificationModule
from app.modules.notification.module import NotificationModuleImpl
from app.modules.session.domain.token import (
    AccessTokenIssuer,
    AccessTokenVerifier,
    SessionIdGenerator,
)
from app.modules.session.infrastructure.repository import RedisSessionRepository
from app.modules.session.infrastructure.token_provider import JwtTokenProvider
from app.modules.session.interface import SessionModule
from app.modules.session.module import SessionModuleImpl
from app.modules.user.infrastructure.repository import SqlUserRepository
from app.modules.user.interface import UserModule
from app.modules.user.module import UserModuleImpl
from app.modules.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.verification.interface import VerificationModule
from app.modules.verification.module import VerificationModuleImpl


def _provider() -> JwtTokenProvider:
    return JwtTokenProvider(
        SETTINGS.SECRET_KEY,
        SETTINGS.ALGORITHM,
        timedelta(minutes=SETTINGS.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def session_ids() -> SessionIdGenerator:
    return _provider()


def access_token_issuer() -> AccessTokenIssuer:
    return _provider()


def access_token_verifier() -> AccessTokenVerifier:
    return _provider()


async def session() -> SessionModule:
    return SessionModuleImpl(
        RedisSessionRepository(
            await redis_manager.get_client(), SETTINGS.REFRESH_TOKEN_EXPIRE_DAYS
        ),
        _provider(),
    )


async def verification() -> VerificationModule:
    return VerificationModuleImpl(
        RedisVerificationRepository(
            await redis_manager.get_client(),
            SETTINGS.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES,
            SETTINGS.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
        )
    )


def user(db: AsyncSession, *, for_change: bool = False) -> UserModule:
    return UserModuleImpl(SqlUserRepository(db, for_change=for_change))


def credential(db: AsyncSession) -> CredentialModule:
    return CredentialModuleImpl(SqlCredentialRepository(db), StoredPasswordHasher())


def identity(db: AsyncSession) -> IdentityModule:
    return IdentityModuleImpl(SqlIdentityRepository(db))


def inbox(db: AsyncSession) -> InboxModule:
    return InboxModuleImpl(SqlInboxRepository(db), SETTINGS.EMAIL_BRAND_NAME)


def notification() -> NotificationModule:
    return NotificationModuleImpl(QueuedMailPublisher(MAIL_QUEUE_SERVICE, SETTINGS.APP_BASE_URL))


async def login_attempt() -> LoginAttemptModule:
    return LoginAttemptModuleImpl(
        RedisLoginAttemptRepository(
            await redis_manager.get_client(), SETTINGS.LOGIN_LOCKED_MINUTES
        ),
        SETTINGS.LOGIN_FAILED_LIMIT,
    )
