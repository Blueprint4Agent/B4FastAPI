from typing import Protocol


class MailJobPublisher(Protocol):
    async def publish(self, email: str, name: str, token: str, language: str) -> None: ...
