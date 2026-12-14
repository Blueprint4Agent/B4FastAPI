from dataclasses import dataclass

from app.bindings.session import session
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.session.interface import SessionModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class Logout(BaseUseCase[Input, Output]):
    def __init__(self, session: SessionModule):
        self._session = session

    async def execute(self, data: Input) -> Output:
        await self._session.revoke_all(data.user_id)
        return Output()


async def logout(user_id: int) -> None:
    await Logout(session).execute(Input(user_id))
