from typing import Protocol


class OutboxModule(Protocol):
    """Persist lifecycle notices and manage delivery and recovery."""

    def record_deletion(self, user_id: int, email: str, language: str) -> None: ...
    async def wake_delivery(self) -> None: ...

    async def enqueue(
        self,
        key: str,
        kind: str,
        *,
        email: str,
        name: str,
        language: str,
        plan: str,
        previous_key: str | None,
    ) -> bool: ...
    async def deliver_pending(self) -> None: ...
    async def failures(self, limit: int) -> list[dict]: ...
    async def retry(self, key: str) -> bool: ...
