from dataclasses import dataclass, field

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.authorization.interface import AccessSettings
from app.modules.user.exceptions import (
    AccountDeletionFailed,
)
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    code: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "ACCOUNT_DELETE_CODE_INVALID", "ACCOUNT_DELETE_FAILED")
class VerifyAccountDeletionCode(BaseUseCase[Input, Output]):
    def __init__(self, verification: VerificationModule, access: AccessSettings):
        self._verification = verification
        self._access = access

    @operation_failure(AccountDeletionFailed)
    async def execute(self, data: Input) -> Output:
        self._access.require_email()
        await self._verification.check_deletion_code(data.user_id, data.code)
        return Output()
