from dataclasses import dataclass, field

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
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


class VerifyAccountDeletionCode(BaseUseCase[Input, Output]):
    def __init__(self, verification: VerificationModule):
        self._verification = verification

    async def execute(self, data: Input) -> Output:
        await self._verification.check_deletion_code(data.user_id, data.code)
        return Output()


@operation_failure(AccountDeletionFailed)
@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "ACCOUNT_DELETE_CODE_INVALID", "ACCOUNT_DELETE_FAILED")
@inject
async def verify_deletion_code(
    user_id: int,
    code: str,
    *,
    operation: VerifyAccountDeletionCode,
    access: AccessSettings,
) -> None:
    access.require_email()
    await operation.execute(Input(user_id, code))
