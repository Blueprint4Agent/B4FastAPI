from dataclasses import dataclass, field

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.identity.interface import IdentityModule
from app.modules.inbox.interface import InboxModule
from app.modules.notification.interface import NotificationModule
from app.modules.oauth.interface import OAuthModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    provider: str
    code: str = field(repr=False)
    state: str = field(repr=False)
    redirect_uri: str
    session_id: str = field(repr=False)
    ip: str
    agent: str | None
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int
    email: str
    name: str
    created: bool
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
        refresh = self._session.issue_refresh()
        return Output(user.id, user.email, user.name, created, refresh)

    async def after_commit(self, data: Input, result: Output) -> None:
        if result.created:
            await self._notification.welcome(result.email, result.name, data.language)
        await self._session.store(
            result.user_id, data.session_id, result.refresh_token, remember=True
        )
