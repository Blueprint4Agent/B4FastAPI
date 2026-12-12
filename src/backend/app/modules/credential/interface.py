from collections.abc import Awaitable, Callable
from typing import Protocol

PasswordChange = Callable[[], Awaitable[None]]


class CredentialModule(Protocol):
    """Verify and update passwords without exposing digests."""

    async def create(self, user_id: int, password: str) -> None: ...
    async def authenticate(self, user_id: int | None, password: str) -> int | None: ...
    async def prepare_change(self, user_id: int, password: str) -> PasswordChange:
        """Bind a validated update to this transaction without exposing the digest."""
        ...

    async def reset(self, user_id: int, password: str) -> None: ...
    async def password_owner(self, user_id: int) -> int: ...
