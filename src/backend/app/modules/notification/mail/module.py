from datetime import UTC, datetime
from typing import Literal

from app.modules.notification.common.domain.mail import MailDelivery, MailOptionsSource
from app.modules.notification.common.interface import MailJob

from .domain.mail import MailFailureArchive
from .domain.publisher import MailJobPublisher
from .interface import MailModule


class MailModuleImpl(MailModule):
    def __init__(
        self,
        publisher: MailJobPublisher,
        options: MailOptionsSource,
        delivery: MailDelivery,
        archive: MailFailureArchive,
    ):
        self._publisher = publisher
        self._options = options
        self._delivery = delivery
        self._archive = archive

    def enabled(self) -> bool:
        return self._options().enabled

    async def send(self, job: MailJob, expires_at: float) -> Literal["expired"] | None:
        if not self.enabled():
            return None
        if expires_at <= datetime.now(UTC).timestamp():
            return "expired"
        await self._delivery.deliver(job)
        return None

    def retry_after(self, attempt: int) -> int | None:
        return self._options().retry_after(attempt)

    def archive(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None:
        self._archive.save(
            task_id=task_id,
            trace_id=trace_id,
            message=message,
            delivery_attempt=delivery_attempt,
            reason=reason,
        )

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
