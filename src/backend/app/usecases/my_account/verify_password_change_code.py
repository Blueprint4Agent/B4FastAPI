from dataclasses import dataclass, field

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.authorization.interface import AccessSettings
from app.modules.user.exceptions import (
    PasswordChangeFailed,
)
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    code: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


@errors(
    "LOGIN_DISABLED", "EMAIL_DISABLED", "PASSWORD_CHANGE_CODE_INVALID", "PASSWORD_CHANGE_FAILED"
)
class VerifyPasswordChangeCode(BaseUseCase[Input, Output]):
    def __init__(self, verification: VerificationModule, access: AccessSettings):
        self._verification = verification
        self._access = access

    @operation_failure(PasswordChangeFailed)
    async def execute(self, data: Input) -> Output:
        self._access.require_email()
        await self._verification.check_password_code(data.user_id, data.code)
        return Output()
