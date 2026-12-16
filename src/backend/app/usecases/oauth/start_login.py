from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.oauth.interface import OAuthModule, OAuthSettings


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    provider: str
    redirect_uri: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    authorization_url: str = field(repr=False)


class StartOAuthLogin(BaseUseCase[Input, Output]):
    def __init__(self, oauth: OAuthModule, access: AccessSettings, settings: OAuthSettings):
        self._oauth = oauth
        self._access = access
        self._settings = settings

    async def execute(self, data: Input) -> Output:
        self._access.require_login()
        self._settings.require_provider(data.provider)
        return Output(await self._oauth.start(data.provider, data.redirect_uri))
