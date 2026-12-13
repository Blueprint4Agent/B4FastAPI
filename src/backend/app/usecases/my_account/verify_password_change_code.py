from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    code: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class VerifyPasswordChangeCode(BaseUseCase[Input, Output]):
    def __init__(self, verification: VerificationModule):
        self._verification = verification

    async def execute(self, data: Input) -> Output:
        await self._verification.check_password_code(data.user_id, data.code)
        return Output()
