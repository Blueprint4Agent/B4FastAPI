from dataclasses import dataclass, field

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.identity.interface import IdentityModule
from app.modules.inbox.interface import InboxModule
from app.modules.notification.interface import NotificationModule
from app.modules.oauth.interface import OAuthModule, OAuthSettings
from app.modules.session.interface import SessionModule
from app.modules.user.exceptions import OAuthSignupFailed
from app.modules.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    provider: str
    code: str = field(repr=False)
    state: str = field(repr=False)
    redirect_uri: str
    ip: str
    agent: str | None
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int
    email: str
    name: str
    created: bool
    session_id: str = field(repr=False)
    refresh_token: str = field(repr=False)


class CompleteOAuthLogin(BaseUseCase[Input, Output]):
    def __init__(
        self,
        oauth: OAuthModule,
        identity: IdentityModule,
        user: UserModule,
        inbox: InboxModule,
        session: SessionModule,
        notification: NotificationModule,
    ):
        self._oauth = oauth
        self._identity = identity
        self._user = user
        self._inbox = inbox
        self._session = session
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        profile = await self._oauth.authenticate(
            data.provider, data.code, data.state, data.redirect_uri
        )
        linked_id = await self._identity.resolve_oauth(data.provider, profile.identifier)
        user, created = await self._user.oauth_account(linked_id, profile.email, profile.name)
        await self._identity.record_oauth_login(
            user.id, data.provider, profile.identifier, data.ip, data.agent
        )
        if created:
            await self._inbox.welcome(user.id)
        issued = self._session.issue_refresh()
        return Output(
            user.id, user.email, user.name, created, issued.session_id, issued.refresh_token
        )

    async def after_commit(self, data: Input, result: Output) -> None:
        if result.created:
            await self._notification.welcome(result.email, result.name, data.language)
        await self._session.store(
            result.user_id, result.session_id, result.refresh_token, remember=True
        )


@dataclass(frozen=True, slots=True)
class Result:
    session_id: str = field(repr=False)
    refresh_token: str = field(repr=False)
    destination: str


@inject
def failure_destination(*, settings: OAuthSettings) -> str:
    return settings.callback_destination(success=False)


@inject
async def complete(
    *,
    provider: str,
    code: str,
    state: str,
    redirect_uri: str,
    ip: str,
    agent: str | None,
    language: str,
    operation: CompleteOAuthLogin,
    transactions: Transactions,
    access: AccessSettings,
    settings: OAuthSettings,
    oauth: OAuthModule,
) -> Result:
    data = Input(provider, code, state, redirect_uri, ip, agent, language)
    oauth.validate_callback(data.provider, data.code, data.state)
    access.require_login()
    settings.require_provider(data.provider)
    result = await transactions.execute(operation, data, integrity_error=OAuthSignupFailed)
    return Result(
        result.session_id, result.refresh_token, settings.callback_destination(success=True)
    )
