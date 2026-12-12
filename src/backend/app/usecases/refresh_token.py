from dataclasses import dataclass, field

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    session_id: str = field(repr=False)
    refresh_token: str | None = field(repr=False)
    user_id: int | None
    uses_cookies: bool
    csrf: str | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    remember_me: bool


class RefreshToken(BaseUseCase[Input, Output]):
    def __init__(self, user: UserModule, session: SessionModule):
        self._user = user
        self._session = session

    @transactional
    async def execute(self, data: Input) -> Output:
        renewal = await self._session.authenticate_refresh(
            data.session_id,
            data.refresh_token,
            data.user_id,
            uses_cookies=data.uses_cookies,
            csrf=data.csrf,
        )
        user = await self._user.get_by_id(renewal.user_id)
        access = await self._session.refresh(renewal, user.email)
        return Output(access, renewal.refresh_token, renewal.remember_me)
