from typing import Literal, Protocol

from app.modules.notification.common.interface import MailJob


class MailDispatchModule(Protocol):
    def enabled(self) -> bool: ...
    async def send(self, job: MailJob, expires_at: float) -> Literal["expired"] | None: ...
    def retry_after(self, attempt: int) -> int | None: ...
    def archive(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None: ...
