from typing import Protocol


class InboxModule(Protocol):
    async def welcome(self, user_id: int) -> None: ...
