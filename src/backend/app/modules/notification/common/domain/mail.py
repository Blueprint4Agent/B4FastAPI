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


class MailDelivery(Protocol):
    async def deliver(self, job: MailJob) -> None: ...
    async def send_lifecycle_email(
        self, *, kind: str, email: str, name: str, language: str, plan: str
    ) -> None: ...


class MailOptionsSource(Protocol):
    def __call__(self) -> MailOptions: ...
