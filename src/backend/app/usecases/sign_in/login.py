from dataclasses import dataclass, field

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.login_attempt.interface import LoginAttemptModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule
from app.usecases.contracts.principal import Principal
from app.usecases.contracts.sign_in import LoginForm, LoginResponse


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    form: LoginForm = field(repr=False)
    ip: str
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user: Principal
    session_id: str = field(repr=False)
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
        *,
        access: AccessSettings,
    ):
        self._verification_required = access.email
        self._user = user
        self._credential = credential
        self._identity = identity
        self._attempts = attempts
        self._session = session

    @transactional
    async def execute(self, data: Input) -> Output:
        await self._attempts.check(data.ip)
        user_id = await self._identity.resolve_email(data.form.email)
        authenticated_id = await self._credential.authenticate(user_id, data.form.password)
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
        )

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._session.store(
            result.user.id, result.session_id, result.refresh_token, data.form.remember_me
        )


@dataclass(frozen=True, slots=True)
class Result:
    response: LoginResponse = field(repr=False)
    session_id: str = field(repr=False)


@errors("LOGIN_DISABLED", "INVALID_CREDENTIALS", "EMAIL_NOT_VERIFIED", "ACCOUNT_LOCKED")
@inject
async def login(
    data: Input,
    *,
    operation: Login,
    transactions: Transactions,
    access: AccessSettings,
) -> Result:
    access.require_login()
    result = await transactions.execute(operation, data)
    return Result(LoginResponse.model_validate(result, from_attributes=True), result.session_id)
