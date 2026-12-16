from typing import Protocol


class OutboxWakeup(Protocol):
    async def wake_lifecycle(self) -> None: ...
