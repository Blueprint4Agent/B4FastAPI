from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.session.interface import SessionModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    session_id: str | None = field(repr=False)
    token: str | None = field(repr=False)
    requested: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    csrf_token: str = field(repr=False)


class BootstrapCsrf(BaseUseCase[Input, Output]):
    def __init__(self, access: AccessSettings, session: SessionModule):
        self._access = access
        self._session = session

    async def execute(self, data: Input) -> Output:
        self._access.require_login()
        return Output(
            csrf_token=await self._session.bootstrap_csrf(
                data.session_id or "", data.token, requested=data.requested
            )
        )
