from typing import Protocol


class TaskPublisher(Protocol):
    async def publish(self, name: str, *, payload: dict[str, object]) -> str: ...
