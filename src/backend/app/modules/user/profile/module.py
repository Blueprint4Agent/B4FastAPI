from app.modules.user.common.domain.nickname import Nickname
from app.modules.user.common.exceptions import UserNotFound
from app.modules.user.profile.exceptions import ProfileUpdateFailed

from .domain.keyboard_shortcuts import KeyboardShortcuts
from .domain.region_code import RegionCode
from .interface import ProfileChanges, ProfileInfo, ProfileModule
from .repository import ProfileRepository


class ProfileModuleImpl(ProfileModule):
    def __init__(self, repository: ProfileRepository):
        self._repository = repository

    async def find_profile(self, user_id: int) -> ProfileInfo | None:
        return await self._repository.profile(user_id)

    async def profile(self, user_id: int) -> ProfileInfo:
        user = await self._repository.profile(user_id)
        if user is None:
            raise UserNotFound()
        return user

    async def update_profile(self, user_id: int, changes: ProfileChanges) -> ProfileInfo:
        changes = changes.copy()
        if "name" in changes:
            changes["name"] = Nickname(changes["name"]).value
        if "location" in changes:
            region = RegionCode.optional(changes["location"])
            changes["location"] = region.value if region else None
        if changes.get("keyboard_shortcuts") is not None:
            changes["keyboard_shortcuts"] = KeyboardShortcuts(
                changes["keyboard_shortcuts"]
            ).as_dict()
        user = await self._repository.update_profile(user_id, changes)
        if user is None:
            raise ProfileUpdateFailed()
        return user
