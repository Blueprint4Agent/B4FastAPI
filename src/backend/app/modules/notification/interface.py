from dataclasses import dataclass
from typing import Literal, Protocol

MAIL_TASK_NAME = "b4fastapi.mail.send"


MailKind = Literal[
    "signup_verification", "password_reset", "welcome", "account_deletion", "password_change"
]


@dataclass(frozen=True)
class MailJob:
    kind: MailKind
    to_email: str
    user_name: str
    language: str
    link: str
    code: str | None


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


class NotificationModule(Protocol):
    """Request account mail and operate the lifecycle outbox without exposing storage."""

    async def request_verification(
        self, email: str, name: str, token: str, language: str
    ) -> None: ...
    async def request_password_reset(
        self, email: str, name: str, token: str, language: str
    ) -> None: ...
    async def welcome(self, email: str, name: str, language: str) -> None: ...
    async def password_change(self, email: str, name: str, code: str, language: str) -> None: ...
    async def account_deletion(self, email: str, name: str, code: str, language: str) -> None: ...
    def record_deletion(self, user_id: int, email: str, language: str) -> None: ...
    async def wake_delivery(self) -> None: ...

    async def enqueue(
        self,
        key: str,
        kind: str,
        *,
        email: str,
        name: str,
        language: str,
        plan: str,
        previous_key: str | None,
    ) -> bool: ...
    async def deliver_pending(self) -> None: ...
    async def failures(self, limit: int) -> list[dict]: ...
    async def retry(self, key: str) -> bool: ...
