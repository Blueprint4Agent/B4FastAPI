from dataclasses import dataclass, field

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.credential.interface import CredentialModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    code: str = field(repr=False)
    password: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int


class ChangePassword(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        credential: CredentialModule,
        verification: VerificationModule,
        session: SessionModule,
    ):
        self._user = user
        self._credential = credential
        self._verification = verification
        self._session = session

    @transactional
    async def execute(self, data: Input) -> Output:
        await self._user.ensure_active(data.user_id)
        current = await self._credential.require(data.user_id)
        await self._verification.consume_password_code(data.user_id, data.code)
        # Renewal must fail closed before the credential can change.
        await self._session.revoke_all(data.user_id)
        await self._credential.change(current, data.password)
        return Output(data.user_id)
