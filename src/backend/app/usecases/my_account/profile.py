from dataclasses import dataclass
from datetime import datetime
from typing import TypedDict

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import transactional
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.user.interface import AccountModule


class ProfileChanges(TypedDict, total=False):
    name: str
    bio: str | None
    location: str | None
    keyboard_shortcuts: dict[str, list[str]] | None


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    changes: ProfileChanges


@dataclass(frozen=True, slots=True)
class GetProfileInput(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    id: int
    email: str
    name: str
    role: str
    created_at: datetime
    is_verified: bool
    profile_image_url: str | None
    keyboard_shortcuts: dict[str, list[str]] | None
    bio: str | None
    location: str | None
    has_password: bool
    oauth_providers: tuple[str, ...]


class ProfileReader:
    def __init__(
        self, accounts: AccountModule, identities: IdentityModule, credentials: CredentialModule
    ):
        self._accounts = accounts
        self._identities = identities
        self._credentials = credentials

    async def _output(self, user_id: int, profile: dict) -> Output:
        return Output(
            **profile,
            has_password=await self._credentials.has_password(user_id),
            oauth_providers=await self._identities.connected_providers(user_id),
        )


class GetProfile(ProfileReader, BaseUseCase[GetProfileInput, Output]):
    @transactional
    async def execute(self, data: GetProfileInput) -> Output:
        profile = await self._accounts.profile(data.user_id)
        return await self._output(data.user_id, profile)


@errors("PROFILE_UPDATE_FAILED")
class UpdateProfile(ProfileReader, BaseUseCase[Input, Output]):
    @transactional
    async def execute(self, data: Input) -> Output:
        profile = await self._accounts.update_profile(data.user_id, dict(data.changes))
        return await self._output(data.user_id, profile)
