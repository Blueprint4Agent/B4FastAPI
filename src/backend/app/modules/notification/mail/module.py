from datetime import UTC, datetime
from typing import Literal

from app.modules.notification.common.domain.mail import MailDelivery, MailOptionsSource
from app.modules.notification.common.interface import MailJob

from .domain.mail import MailFailureArchive
from .interface import MailDispatchModule


class MailDispatchModuleImpl(MailDispatchModule):
    def __init__(
        self, options: MailOptionsSource, delivery: MailDelivery, archive: MailFailureArchive
    ):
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
