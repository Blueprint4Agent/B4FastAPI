from app.common.logging import get_logger, mask_email
from app.config.runtime import celery_config, mail_config
from app.infrastructure.mail.interface import MailMessage, MailTransport

from ..domain.mail import MailDelivery, MailOptions, MailOptionsSource
from ..interface import MailJob
from .templates import (
    EmailContent,
    build_account_deletion_email,
    build_lifecycle_email,
    build_password_change_email,
    build_password_reset_email,
    build_verification_email,
    build_welcome_email,
)

logger = get_logger(__name__)


class NotificationDelivery(MailDelivery):
    def __init__(self, options: MailOptionsSource, transport: MailTransport):
        self._options = options
        self._transport = transport

    async def deliver(self, job: MailJob) -> None:
        options = self._options()
        if not options.enabled:
            return
        if job.kind in ("account_deletion", "password_change"):
            if not job.code:
                raise ValueError("Missing verification code")
            build_code = (
                build_account_deletion_email
                if job.kind == "account_deletion"
                else build_password_change_email
            )
            content = build_code(
                name=job.user_name, code=job.code, app_name=options.brand, language=job.language
            )
        else:
            build_link = {
                "signup_verification": build_verification_email,
                "password_reset": build_password_reset_email,
                "welcome": build_welcome_email,
            }[job.kind]
            content = build_link(
                name=job.user_name,
                link=job.link.strip(),
                app_name=options.brand,
                language=job.language,
            )
        await self._send(job.to_email, content)
        logger.info("Email delivered (type=%s, to=%s).", job.kind, mask_email(job.to_email))

    async def send_lifecycle_email(
        self, *, kind: str, email: str, name: str, language: str, plan: str
    ) -> None:
        options = self._options()
        if not options.enabled:
            return
        content = build_lifecycle_email(
            kind=kind,
            name=name,
            plan=plan,
            language=language,
            app_name=options.brand,
            link=options.base_url.rstrip("/")
            + ("/home" if kind == "account_deleted" else "/settings?section=billing"),
        )
        await self._send(email, content)

    async def _send(self, email: str, content: EmailContent) -> None:
        await self._transport.send(
            MailMessage(
                to_email=email,
                subject=content.subject,
                text_body=content.text,
                html_body=content.html,
            )
        )


class RuntimeMailOptions(MailOptionsSource):
    def __call__(self) -> MailOptions:
        return MailOptions(
            mail_config.EMAIL_ENABLED,
            mail_config.APP_BASE_URL,
            mail_config.EMAIL_BRAND_NAME,
            celery_config.EMAIL_QUEUE_MAX_RETRIES,
            celery_config.EMAIL_QUEUE_RETRY_DELAY_SECONDS,
        )
