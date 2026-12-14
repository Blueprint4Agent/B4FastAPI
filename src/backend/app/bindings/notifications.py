"""Bind mail adapters to the outbox and shared verification lifetime settings."""

from cryptography.fernet import Fernet

from app.common.providers.celery import task_publisher
from app.common.providers.database import transactions
from app.common.providers.mail import mail_transport
from app.common.providers.redis import broker_hash_writer, get_redis_client
from app.config.runtime import (
    application_config,
    celery_config,
    mail_config,
    session_config,
    verification_config,
)
from app.models.notification import Notification
from app.modules.inbox.domain.welcome import Welcome
from app.modules.inbox.infrastructure.repository import SqlInboxRepository
from app.modules.inbox.interface import InboxModule
from app.modules.inbox.module import InboxModuleImpl
from app.modules.notification.domain.mail import (
    MailDelivery,
    MailFailureArchive,
    MailOptions,
    MailQueue,
)
from app.modules.notification.domain.publisher import MailJobPublisher
from app.modules.notification.infrastructure.archive import NotificationFailureArchive
from app.modules.notification.infrastructure.delivery import NotificationDelivery
from app.modules.notification.infrastructure.publisher import QueuedMailPublisher
from app.modules.notification.infrastructure.queue import NotificationQueue
from app.modules.notification.infrastructure.repository import (
    NotificationKind,
    SqlNotificationRepository,
    build_notification,
    outbox_cipher,
)
from app.modules.notification.interface import NotificationModule
from app.modules.notification.module import NotificationModuleImpl
from app.modules.notification.repository import NotificationRepository
from app.modules.verification.domain.policy import EmailCodePolicy
from app.modules.verification.infrastructure.repository import RedisVerificationRepository
from app.modules.verification.module import VerificationModuleImpl
from app.modules.verification.repository import VerificationRepository


def mail_options() -> MailOptions:
    return MailOptions(
        mail_config.EMAIL_ENABLED, mail_config.APP_BASE_URL, mail_config.EMAIL_BRAND_NAME
    )


mail_failure_archive: MailFailureArchive = NotificationFailureArchive(
    broker_hash_writer, celery_config.CELERY_KEY_PREFIX
)
mail_queue: MailQueue = NotificationQueue(
    mail_options,
    task_publisher,
    verification_config.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES,
    verification_config.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
)
mail_delivery: MailDelivery = NotificationDelivery(mail_options, mail_transport)


def welcome_message() -> Welcome:
    return Welcome(mail_config.EMAIL_BRAND_NAME)


def cipher() -> Fernet:
    return outbox_cipher(session_config.SECRET_KEY)


def notification_row(key: str, kind: NotificationKind, **payload: str) -> Notification:
    return build_notification(session_config.SECRET_KEY, key, kind, **payload)


def mail_publisher() -> MailJobPublisher:
    return QueuedMailPublisher(application_config.APP_BASE_URL, mail_queue)


outbox: NotificationRepository = SqlNotificationRepository(
    transactions.current_session, session_config.SECRET_KEY
)
verification_tokens: VerificationRepository = RedisVerificationRepository(
    get_redis_client,
    verification_config.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES,
    verification_config.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
    secret=session_config.SECRET_KEY,
)


verification = VerificationModuleImpl(verification_tokens)


def notifications() -> NotificationModule:
    return NotificationModuleImpl(mail_publisher(), outbox)


def inbox() -> InboxModule:
    return InboxModuleImpl(SqlInboxRepository(transactions.current_session), welcome_message())


def code_window() -> tuple[int, int]:
    return EmailCodePolicy.TTL_SECONDS, EmailCodePolicy.COOLDOWN_SECONDS
