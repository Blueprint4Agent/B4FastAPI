from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject, transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.identity.interface import IdentityModule
from app.modules.auth.oauth.interface import OAuthModule, OAuthSettings
from app.modules.auth.session.interface import SessionModule
from app.modules.notification.inbox.interface import InboxModule
from app.modules.notification.outbox.interface import NotificationModule
from app.modules.user.user.exceptions import OAuthSignupFailed
from app.modules.user.user.interface import UserModule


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
    destination: str


class CompleteOAuthLogin(BaseUseCase[Input, Output]):
    def __init__(
        self,
        oauth: OAuthModule,
        identity: IdentityModule,
        user: UserModule,
        inbox: InboxModule,
        session: SessionModule,
        notification: NotificationModule,
        access: AccessSettings,
        settings: OAuthSettings,
    ):
        self._oauth = oauth
        self._identity = identity
        self._user = user
        self._inbox = inbox
        self._session = session
        self._notification = notification
        self._access = access
        self._settings = settings

    def before_execute(self, data: Input) -> None:
        self._oauth.validate_callback(data.provider, data.code, data.state)
        self._access.require_login()
        self._settings.require_provider(data.provider)

    @transactional(integrity_error=OAuthSignupFailed)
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
            user.id,
            user.email,
            user.name,
            created,
            issued.session_id,
            issued.refresh_token,
            self._settings.callback_destination(success=True),
        )

    async def after_commit(self, data: Input, result: Output) -> None:
        if result.created:
            await self._notification.welcome(result.email, result.name, data.language)
        await self._session.store(
            result.user_id, result.session_id, result.refresh_token, remember=True
        )


@inject
def failure_destination(*, settings: OAuthSettings) -> str:
    return settings.callback_destination(success=False)
