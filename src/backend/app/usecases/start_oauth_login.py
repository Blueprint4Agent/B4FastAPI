from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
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
