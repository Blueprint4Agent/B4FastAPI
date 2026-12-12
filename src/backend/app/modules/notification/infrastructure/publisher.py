from urllib.parse import urlencode, urljoin

from app.core.mail.queue import MailQueueService

from ..domain.publisher import MailJobPublisher


class QueuedMailPublisher(MailJobPublisher):
    def __init__(self, queue: MailQueueService, base_url: str):
        self._queue = queue
        self._base_url = base_url

    async def publish(self, email: str, name: str, token: str, language: str) -> None:
        url = urljoin(self._base_url.rstrip("/") + "/", "verify-email")
        link = url + "?" + urlencode({"token": token})
        await self._queue.enqueue_signup_verification(
            to_email=email, user_name=name, link=link, language=language
        )
