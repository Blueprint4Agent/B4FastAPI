from typing import Protocol


class NotificationModule(Protocol):
    """Enqueue verification mail after signup commits."""

    async def request_verification(
        self, email: str, name: str, token: str, language: str
    ) -> None: ...
