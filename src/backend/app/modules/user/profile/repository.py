from typing import Protocol

from .interface import ProfileChanges, ProfileInfo


class ProfileRepository(Protocol):
    async def profile(self, user_id: int) -> ProfileInfo | None: ...
    async def update_profile(self, user_id: int, changes: ProfileChanges) -> ProfileInfo | None: ...
