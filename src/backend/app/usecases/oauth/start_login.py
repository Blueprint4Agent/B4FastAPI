from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.authorization.interface import AccessSettings
from app.modules.oauth.interface import OAuthModule, OAuthSettings


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    provider: str
    redirect_uri: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    authorization_url: str = field(repr=False)


@errors("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID", "OAUTH_PROVIDER_NOT_ENABLED")
class StartOAuthLogin(BaseUseCase[Input, Output]):
    def __init__(self, oauth: OAuthModule, access: AccessSettings, settings: OAuthSettings):
        self._oauth = oauth
        self._access = access
        self._settings = settings

    async def execute(self, data: Input) -> Output:
        self._access.require_login()
        self._settings.require_provider(data.provider)
        return Output(await self._oauth.start(data.provider, data.redirect_uri))
