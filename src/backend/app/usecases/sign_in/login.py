from dataclasses import dataclass, field

from app.common.domain.email import Email
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.credential.interface import CredentialModule
from app.modules.auth.identity.interface import IdentityModule
from app.modules.auth.login_attempt.interface import LoginAttemptModule
from app.modules.auth.session.interface import SessionModule
from app.modules.user.account.interface import AccountModule
from app.usecases.request_access.principal import Principal


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: Email
    password: str = field(repr=False)
    remember_me: bool
    ip: str
    user_agent: str | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "email", Email.parse(self.email))


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user: Principal
    session_id: str = field(repr=False)
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    remember_me: bool


class Login(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: AccountModule,
        credential: CredentialModule,
        identity: IdentityModule,
        attempts: LoginAttemptModule,
        session: SessionModule,
        *,
        access: AccessSettings,
    ):
        self._verification_required = access.email
        self._user = user
        self._credential = credential
        self._identity = identity
        self._attempts = attempts
        self._session = session
        self._access = access

    def before_execute(self, data: Input) -> None:
        self._access.require_login()

    @transactional
    async def execute(self, data: Input) -> Output:
        await self._attempts.check(data.ip)
        user_id = await self._identity.resolve_email(data.email)
        authenticated_id = await self._credential.authenticate(user_id, data.password)
        user = await self._user.login(
            authenticated_id, verification_required=self._verification_required
        )
        if user is None:
            await self._attempts.reject(data.ip)
        await self._attempts.reset(data.ip)
        providers = await self._identity.record_login(user.id, user.email, data.ip, data.user_agent)
        issued = self._session.issue(user.id, user.email)
        return Output(
            user=Principal.from_user(user, has_password=True, oauth_providers=providers),
            session_id=issued.session_id,
            access_token=issued.access_token,
            refresh_token=issued.refresh_token,
            remember_me=data.remember_me,
        )

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._session.store(
            result.user.id, result.session_id, result.refresh_token, result.remember_me
        )
