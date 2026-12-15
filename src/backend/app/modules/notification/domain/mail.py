from dataclasses import dataclass
from typing import Literal, Protocol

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


@dataclass(frozen=True)
class MailOptions:
    enabled: bool
    base_url: str
    brand: str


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


MAIL_TASK_NAME = "b4fastapi.mail.send"


class MailOptionsSource(Protocol):
    def __call__(self) -> MailOptions: ...
