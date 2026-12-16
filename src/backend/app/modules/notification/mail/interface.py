from typing import Literal, Protocol

from app.modules.notification.common.interface import MailJob


class MailModule(Protocol):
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

    async def request_verification(
        self, email: str, name: str, token: str, language: str
    ) -> None: ...

    async def request_password_reset(
        self, email: str, name: str, token: str, language: str
    ) -> None: ...

    async def welcome(self, email: str, name: str, language: str) -> None: ...

    async def password_change(self, email: str, name: str, code: str, language: str) -> None: ...

    async def account_deletion(self, email: str, name: str, code: str, language: str) -> None: ...
