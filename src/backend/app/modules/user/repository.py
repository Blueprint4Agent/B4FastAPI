from typing import Protocol

from .domain.entity import User


class UserRepository(Protocol):
    async def create(self, email: str, name: str, *, verified: bool) -> User: ...
    async def active(self, user_id: int) -> User | None: ...
    async def is_active_for_change(self, user_id: int) -> bool:
        """If active, keep that status stable until the transaction ends."""
        ...
