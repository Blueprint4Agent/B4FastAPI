import logging
from urllib.parse import urlencode, urljoin

from app.config.runtime import application_config, billing_config, mail_config

from ..domain.mail import MailQueue
from ..domain.policy import DeliveryPolicy, OutboxPolicy
from ..domain.publisher import MailJobPublisher


class QueuedMailPublisher(MailJobPublisher):
    def __init__(self, queue: MailQueue):
        self._queue = queue
        self._base_url = application_config.APP_BASE_URL

    def _link(self, path: str, token: str) -> str:
        url = urljoin(self._base_url.rstrip("/") + "/", path)
        return url + "?" + urlencode({"token": token})

    async def verification(self, email: str, name: str, token: str, language: str) -> None:
        await self._queue.enqueue_signup_verification(
            to_email=email,
            user_name=name,
            link=self._link("verify-email", token),
            language=language,
        )

    async def password_reset(self, email: str, name: str, token: str, language: str) -> None:
        await self._queue.enqueue_password_reset(
            to_email=email,
            user_name=name,
            link=self._link("reset-password", token),
            language=language,
        )

    async def welcome(self, email: str, name: str, language: str) -> None:
        try:
            await self._queue.enqueue_welcome(to_email=email, user_name=name, language=language)
        except Exception:
            # Activation or OAuth signup has already committed.
            logging.getLogger(__name__).exception("Welcome email publication failed.")

    async def password_change(self, email: str, name: str, code: str, language: str) -> None:
        await self._queue.enqueue_password_change(
            to_email=email, user_name=name, code=code, language=language
        )

    async def account_deletion(self, email: str, name: str, code: str, language: str) -> None:
        await self._queue.enqueue_account_deletion(
            to_email=email, user_name=name, code=code, language=language
        )

    async def wake_delivery(self) -> None:
        try:
            await self._queue.wake_lifecycle()
        except Exception:
            logging.getLogger(__name__).warning(
                "Notification wake-up unavailable; durable outbox retained."
            )


def provide_outbox_policy() -> DeliveryPolicy:
    return OutboxPolicy(mail_config.EMAIL_ENABLED, billing_config.STRIPE_ENABLED)
