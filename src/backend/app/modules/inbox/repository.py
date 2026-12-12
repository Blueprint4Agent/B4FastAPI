from typing import Protocol


class InboxRepository(Protocol):
    async def add_welcome(self, user_id: int, title: str, body: str) -> None: ...
