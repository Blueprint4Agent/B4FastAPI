from urllib.parse import urlencode, urljoin

from app.common.logging import report_error
from app.config.runtime import application_config

from ..domain.mail import MailQueue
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
        except Exception as exc:
            # Activation or OAuth signup has already committed.
            report_error(exc, code="WELCOME_EMAIL_QUEUE_FAILED")

    async def password_change(self, email: str, name: str, code: str, language: str) -> None:
        await self._queue.enqueue_password_change(
            to_email=email, user_name=name, code=code, language=language
        )

    async def account_deletion(self, email: str, name: str, code: str, language: str) -> None:
        await self._queue.enqueue_account_deletion(
            to_email=email, user_name=name, code=code, language=language
        )
