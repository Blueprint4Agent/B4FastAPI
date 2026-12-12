from typing import Protocol


class InboxModule(Protocol):
    """Write the welcome item in the signup transaction."""

    async def welcome(self, user_id: int) -> None: ...
