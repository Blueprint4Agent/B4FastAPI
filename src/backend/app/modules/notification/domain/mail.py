from dataclasses import dataclass
from typing import Protocol

from ..interface import MailJob


@dataclass(frozen=True)
class MailOptions:
    enabled: bool
    base_url: str
    brand: str
    max_retries: int = 0
    retry_delay: int = 0

    def retry_after(self, attempt: int) -> int | None:
        return max(0, self.retry_delay) if attempt < max(0, self.max_retries) else None


class MailQueue(Protocol):
    async def wake_lifecycle(self) -> None: ...
    async def enqueue_signup_verification(
        self, *, to_email: str, user_name: str, link: str, language: str
    ) -> None: ...
    async def enqueue_password_reset(
        self, *, to_email: str, user_name: str, link: str, language: str
    ) -> None: ...
    async def enqueue_welcome(self, *, to_email: str, user_name: str, language: str) -> None: ...
    async def enqueue_account_deletion(
        self, *, to_email: str, user_name: str, code: str, language: str
    ) -> None: ...
    async def enqueue_password_change(
        self, *, to_email: str, user_name: str, code: str, language: str
    ) -> None: ...


class MailDelivery(Protocol):
    async def deliver(self, job: MailJob) -> None: ...
    async def send_lifecycle_email(
        self, *, kind: str, email: str, name: str, language: str, plan: str
    ) -> None: ...


class MailFailureArchive(Protocol):
    def save(
        self,
        *,
        task_id: str,
        trace_id: str,
        message: dict[str, object],
        delivery_attempt: int,
        reason: str,
    ) -> None:
        """Store one terminal failure per task. Raise OSError on storage failure."""
        ...


class MailOptionsSource(Protocol):
    def __call__(self) -> MailOptions: ...
