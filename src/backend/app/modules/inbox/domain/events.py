from typing import Protocol


class InboxPublisher(Protocol):
    async def __call__(self, user_id: int) -> None: ...
