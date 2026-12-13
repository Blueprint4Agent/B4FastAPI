"""Bind mail adapters to the outbox and shared verification lifetime settings."""

from cryptography.fernet import Fernet

from app.common.config.runtime import (
    application_config,
    mail_config,
    session_config,
    verification_config,
)
from app.common.database import transactions
from app.common.redis import get_redis_client
from app.models.notification import Notification
from app.modules.inbox.domain.welcome import Welcome
from app.modules.notification.domain.publisher import MailJobPublisher
from app.modules.notification.infrastructure.publisher import QueuedMailPublisher
from app.modules.notification.infrastructure.repository import (
    NotificationKind,
    SqlNotificationRepository,
    build_notification,
    outbox_cipher,
)
from app.modules.notification.repository import NotificationRepository
from app.modules.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.verification.repository import VerificationRepository


def welcome_message() -> Welcome:
    return Welcome(mail_config.EMAIL_BRAND_NAME)


def cipher() -> Fernet:
    return outbox_cipher(session_config.SECRET_KEY)


def notification_row(key: str, kind: NotificationKind, **payload: str) -> Notification:
    return build_notification(session_config.SECRET_KEY, key, kind, **payload)


def mail_publisher() -> MailJobPublisher:
    return QueuedMailPublisher(application_config.APP_BASE_URL)


outbox: NotificationRepository = SqlNotificationRepository(
    transactions.current_session, session_config.SECRET_KEY
)
verification_tokens: VerificationRepository = RedisVerificationRepository(
    get_redis_client,
    verification_config.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES,
    verification_config.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
    secret=session_config.SECRET_KEY,
)
