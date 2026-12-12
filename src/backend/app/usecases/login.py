from dataclasses import dataclass, field
from datetime import datetime

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.login_attempt.interface import LoginAttemptModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: str
    password: str = field(repr=False)
    ip: str
    user_agent: str | None
    session_id: str = field(repr=False)
    remember_me: bool
    verification_required: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int
    email: str
    name: str
    role: str
    created_at: datetime
    is_verified: bool
    profile_image_url: str | None
    keyboard_shortcuts: dict[str, list[str]] | None
    bio: str | None
    location: str | None
    providers: tuple[str, ...]
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)


class Login(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        credential: CredentialModule,
        identity: IdentityModule,
        attempts: LoginAttemptModule,
        session: SessionModule,
    ):
        self._user = user
        self._credential = credential
        self._identity = identity
        self._attempts = attempts
        self._session = session

    @transactional
    async def execute(self, data: Input) -> Output:
        await self._attempts.check(data.ip)
        user_id = await self._identity.resolve_email(data.email)
        authenticated_id = await self._credential.authenticate(user_id, data.password)
        user = await self._user.login(
            authenticated_id, verification_required=data.verification_required
        )
        if user is None:
            await self._attempts.reject(data.ip)
        await self._attempts.reset(data.ip)
        providers = await self._identity.record_login(user.id, user.email, data.ip, data.user_agent)
        access, refresh = self._session.issue(user.id, user.email)
        return Output(
            user_id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            created_at=user.created_at,
            is_verified=user.is_verified,
            profile_image_url=user.profile_image_url,
            keyboard_shortcuts=user.keyboard_shortcuts,
            bio=user.bio,
            location=user.location,
            providers=providers,
            access_token=access,
            refresh_token=refresh,
        )

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._session.store(
            result.user_id, data.session_id, result.refresh_token, data.remember_me
        )
