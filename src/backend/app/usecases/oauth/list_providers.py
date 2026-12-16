from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.oauth.interface import OAuthSettings


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    providers: tuple[str, ...]


class ListProviders(BaseUseCase[Input, Output]):
    def __init__(self, access: AccessSettings, settings: OAuthSettings):
        self._access = access
        self._settings = settings

    async def execute(self, data: Input) -> Output:
        self._access.require_login()
        return Output(tuple(self._settings.enabled_providers()))
