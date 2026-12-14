from dataclasses import dataclass, field

from app.bindings.oauth import oauth, require_provider
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.oauth.interface import OAuthModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    provider: str
    redirect_uri: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    authorization_url: str = field(repr=False)


class StartOAuthLogin(BaseUseCase[Input, Output]):
    def __init__(self, oauth: OAuthModule):
        self._oauth = oauth

    async def execute(self, data: Input) -> Output:
        return Output(await self._oauth.start(data.provider, data.redirect_uri))


@errors("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID", "OAUTH_PROVIDER_NOT_ENABLED")
async def start(data: Input) -> str:
    require_provider(data.provider)
    result = await StartOAuthLogin(oauth).execute(data)
    return result.authorization_url
