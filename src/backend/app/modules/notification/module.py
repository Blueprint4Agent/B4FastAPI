from .domain.publisher import MailJobPublisher
from .interface import NotificationModule
from .repository import NotificationRepository


class NotificationModuleImpl(NotificationModule):
    def __init__(self, publisher: MailJobPublisher, repository: NotificationRepository):
        self._repository = repository
        self._publisher = publisher

    async def request_verification(self, email: str, name: str, token: str, language: str) -> None:
        await self._publisher.verification(email, name, token, language)

    async def request_password_reset(
        self, email: str, name: str, token: str, language: str
    ) -> None:
        await self._publisher.password_reset(email, name, token, language)

    async def welcome(self, email: str, name: str, language: str) -> None:
        await self._publisher.welcome(email, name, language)

    async def password_change(self, email: str, name: str, code: str, language: str) -> None:
        await self._publisher.password_change(email, name, code, language)

    async def account_deletion(self, email: str, name: str, code: str, language: str) -> None:
        await self._publisher.account_deletion(email, name, code, language)

    def record_deletion(self, user_id: int, email: str, language: str) -> None:
        self._repository.record_deletion(user_id, email, language)

    async def wake_delivery(self) -> None:
        await self._publisher.wake_delivery()
