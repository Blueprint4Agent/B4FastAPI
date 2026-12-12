from typing import Protocol


class IdentityModule(Protocol):
    """Resolve login identifiers and record provider activity."""

    async def register_email(self, user_id: int, email: str) -> None: ...
    async def resolve_email(self, email: str) -> int | None: ...
    async def record_login(
        self, user_id: int, email: str, ip: str, agent: str | None
    ) -> tuple[str, ...]: ...
