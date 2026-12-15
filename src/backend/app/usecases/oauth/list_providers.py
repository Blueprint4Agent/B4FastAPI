from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.authorization.interface import AccessSettings
from app.modules.oauth.interface import OAuthSettings


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    providers: tuple[str, ...]


@errors("LOGIN_DISABLED", "OAUTH_PROVIDER_CONFIG_INVALID")
class ListProviders(BaseUseCase[Input, Output]):
    def __init__(self, access: AccessSettings, settings: OAuthSettings):
        self._access = access
        self._settings = settings

    async def execute(self, data: Input) -> Output:
        self._access.require_login()
        return Output(tuple(self._settings.enabled_providers()))
