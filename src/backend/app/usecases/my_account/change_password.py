from dataclasses import dataclass, field

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.credential.interface import CredentialModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserChangeModule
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
        user: UserChangeModule,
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
        user = await self._user.get_by_id(data.user_id)
        change_password = await self._credential.prepare_change(user.id, data.password)
        await self._verification.consume_password_code(user.id, data.code)
        await self._session.revoke_all(user.id)
        await change_password()
        return Output(user.id)
