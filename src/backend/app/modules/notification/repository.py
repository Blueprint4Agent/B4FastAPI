from typing import Protocol


class NotificationRepository(Protocol):
    def record_deletion(self, user_id: int, email: str, language: str) -> None: ...
