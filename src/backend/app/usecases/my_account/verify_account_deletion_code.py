from dataclasses import dataclass, field

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.verification.interface import VerificationModule
from app.modules.user.account.exceptions import AccountDeletionFailed


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    code: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class VerifyAccountDeletionCode(BaseUseCase[Input, Output]):
    def __init__(self, verification: VerificationModule, access: AccessSettings):
        self._verification = verification
        self._access = access

    @operation_failure(AccountDeletionFailed)
    async def execute(self, data: Input) -> Output:
        self._access.require_email()
        await self._verification.check_deletion_code(data.user_id, data.code)
        return Output()
