from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.common.logging import get_logger, mask_email
from app.config.runtime import verification_config
from app.infrastructure.celery.interface import TaskPublisher
from app.modules.notification.common.domain.mail import MailOptionsSource
from app.modules.notification.common.interface import MAIL_TASK_NAME, MailKind

from ..domain.mail import MailQueue

logger = get_logger(__name__)


@dataclass
class NotificationQueue(MailQueue):
    options: MailOptionsSource
    publisher: TaskPublisher
    verification_minutes: int = field(
        default_factory=lambda: verification_config.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
    )
    reset_minutes: int = field(
        default_factory=lambda: verification_config.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    )

    async def wake_lifecycle(self) -> None:
        """Wake the durable outbox without placing recipient data in the broker."""
        if self.options().enabled:
            await self.publisher.publish("b4fastapi.notifications.drain", payload={})

    async def enqueue_signup_verification(
        self, *, to_email: str, user_name: str, link: str, language: str
    ) -> None:
        await self._enqueue(
            "signup_verification",
            to_email=to_email,
            user_name=user_name,
            link=link,
            language=language,
            ttl_minutes=self.verification_minutes,
        )

    async def enqueue_password_reset(
        self, *, to_email: str, user_name: str, link: str, language: str
    ) -> None:
        await self._enqueue(
            "password_reset",
            to_email=to_email,
            user_name=user_name,
            link=link,
            language=language,
            ttl_minutes=self.reset_minutes,
        )

    async def enqueue_welcome(self, *, to_email: str, user_name: str, language: str) -> None:
        await self._enqueue(
            "welcome",
            to_email=to_email,
            user_name=user_name,
            link=self.options().base_url.rstrip("/") + "/",
            language=language,
            ttl_minutes=24 * 60,
        )

    async def enqueue_account_deletion(
        self, *, to_email: str, user_name: str, code: str, language: str
    ) -> None:
        await self._enqueue(
            "account_deletion",
            to_email=to_email,
            user_name=user_name,
            link="",
            code=code,
            language=language,
            ttl_minutes=10,
        )

    async def enqueue_password_change(
        self, *, to_email: str, user_name: str, code: str, language: str
    ) -> None:
        await self._enqueue(
            "password_change",
            to_email=to_email,
            user_name=user_name,
            link="",
            code=code,
            language=language,
            ttl_minutes=10,
        )

    async def _enqueue(
        self,
        kind: MailKind,
        *,
        to_email: str,
        user_name: str,
        link: str,
        language: str,
        ttl_minutes: int,
        code: str | None = None,
    ) -> None:
        if not self.options().enabled:
            return
        now = datetime.now(UTC).timestamp()
        await self.publisher.publish(
            MAIL_TASK_NAME,
            payload={
                "message": {
                    "kind": kind,
                    **({"code": code} if kind in ("account_deletion", "password_change") else {}),
                    "to_email": to_email,
                    "user_name": user_name,
                    "link": link,
                    "language": language,
                    "created_at": now,
                    "expires_at": now + ttl_minutes * 60,
                }
            },
        )
        logger.info("Email job queued (type=%s, to=%s).", kind, mask_email(to_email))
