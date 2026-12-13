import asyncio
import logging
import smtplib
from email.message import EmailMessage

from .config import MailConfig
from .interface import MailMessage, MailTransport

logger = logging.getLogger(__name__)


class SMTPMailTransport(MailTransport):
    def __init__(self, settings: MailConfig):
        self._settings = settings

    def validate_configuration(self) -> None:
        errors = self._settings.get_smtp_validation_errors()
        if errors:
            raise ValueError("; ".join(errors))

    def verify_startup(self) -> None:
        with self._open_client():
            return

    async def send(self, message: MailMessage) -> None:
        if not self._settings.EMAIL_ENABLED:
            return
        await asyncio.to_thread(self._send_sync, message)

    def _send_sync(self, message: MailMessage) -> None:
        with self._open_client() as smtp:
            smtp.send_message(self._build_email_message(message))

    def _build_email_message(self, message: MailMessage) -> EmailMessage:
        email_message = EmailMessage()
        email_message["Subject"] = message.subject
        email_message["From"] = self._settings.EMAIL_FROM
        email_message["To"] = message.to_email
        email_message.set_content(message.text_body)
        if message.html_body:
            email_message.add_alternative(message.html_body, subtype="html")
        return email_message

    def _open_client(self) -> smtplib.SMTP:
        smtp_factory = smtplib.SMTP_SSL if self._settings.SMTP_USE_SSL else smtplib.SMTP
        smtp = smtp_factory(
            host=self._settings.SMTP_HOST,
            port=self._settings.SMTP_PORT,
            timeout=self._settings.SMTP_TIMEOUT_SECONDS,
        )
        try:
            smtp.ehlo()
            if self._settings.SMTP_USE_STARTTLS and not self._settings.SMTP_USE_SSL:
                smtp.starttls()
                smtp.ehlo()

            if self._settings.SMTP_USERNAME and self._settings.SMTP_PASSWORD:
                smtp.login(self._settings.SMTP_USERNAME, self._settings.SMTP_PASSWORD)
        except BaseException:
            smtp.close()
            raise
        return smtp

    async def initialize(self) -> None:
        if not self._settings.EMAIL_ENABLED:
            logger.info("Email integration is disabled.")
            return

        try:
            self.validate_configuration()
        except ValueError:
            logger.exception("SMTP configuration validation failed.")
            raise

        logger.info(
            "SMTP integration enabled (host=%s, port=%s, starttls=%s, ssl=%s).",
            self._settings.SMTP_HOST,
            self._settings.SMTP_PORT,
            self._settings.SMTP_USE_STARTTLS,
            self._settings.SMTP_USE_SSL,
        )

        if self._settings.SMTP_VALIDATE_ON_STARTUP:
            await asyncio.to_thread(self.verify_startup)
            logger.info("SMTP startup verification succeeded.")
        else:
            logger.info("SMTP startup verification skipped by configuration.")

    async def check_connection(self) -> None:
        """Authenticate without sending mail; keep probe socket waits short."""
        if not self._settings.EMAIL_ENABLED:
            return
        settings = self._settings.model_copy(update={"SMTP_TIMEOUT_SECONDS": 2})
        provider = SMTPMailTransport(settings)
        provider.validate_configuration()
        await asyncio.to_thread(provider.verify_startup)
