from .domain.publisher import MailJobPublisher
from .interface import NotificationModule


class NotificationModuleImpl(NotificationModule):
    def __init__(self, publisher: MailJobPublisher):
        self._publisher = publisher

    async def request_verification(self, email: str, name: str, token: str, language: str) -> None:
        await self._publisher.publish(email, name, token, language)
