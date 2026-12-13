from dataclasses import dataclass, field
from datetime import datetime

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    access_token: str = field(repr=False)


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


class AuthenticateUser(BaseUseCase[Input, Output]):
    def __init__(
        self,
        session: SessionModule,
        user: UserModule,
        credential: CredentialModule,
        identity: IdentityModule,
    ):
        self._session = session
        self._user = user
        self._credential = credential
        self._identity = identity

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = self._session.authenticate(data.access_token)
        user = await self._user.active_account(user_id)
        return Output(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            created_at=user.created_at,
            is_verified=user.is_verified,
            profile_image_url=user.profile_image_url,
            keyboard_shortcuts=user.keyboard_shortcuts,
            bio=user.bio,
            location=user.location,
            has_password=await self._credential.has_password(user.id),
            oauth_providers=await self._identity.connected_providers(user.id),
        )
