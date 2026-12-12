from typing import Protocol


class NotificationModule(Protocol):
    async def request_verification(
        self, email: str, name: str, token: str, language: str
    ) -> None: ...
