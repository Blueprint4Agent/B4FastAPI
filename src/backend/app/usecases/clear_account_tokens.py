from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.session.interface import SessionModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class ClearAccountTokens(BaseUseCase[Input, Output]):
    def __init__(self, session: SessionModule, verification: VerificationModule):
        self._session = session
        self._verification = verification

    async def execute(self, data: Input) -> Output:
        await self._session.revoke_all(data.user_id)
        await self._verification.clear(data.user_id)
        return Output()
