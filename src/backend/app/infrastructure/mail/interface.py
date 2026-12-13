from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MailMessage:
    to_email: str
    subject: str
    text_body: str
    html_body: str | None = None


class MailTransport(Protocol):
    async def initialize(self) -> None: ...
    async def check_connection(self) -> None: ...
    async def send(self, message: MailMessage) -> None: ...
