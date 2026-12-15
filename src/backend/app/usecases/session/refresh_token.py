from dataclasses import dataclass, field

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule
from app.usecases.contracts.session import RefreshResponse


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    session_id: str | None = field(repr=False)
    refresh_token: str | None = field(repr=False)
    user_id: int | None
    cookie_session_id: str | None = field(repr=False)
    cookie_token: str | None = field(repr=False)
    csrf: str | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    remember_me: bool
    session_id: str = field(repr=False)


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
            cookie_session_id=data.cookie_session_id,
            cookie_token=data.cookie_token,
            csrf=data.csrf,
        )
        user = await self._user.active_account(renewal.user_id)
        access = await self._session.refresh(renewal, user.email)
        return Output(access, renewal.refresh_token, renewal.remember_me, renewal.session_id)


@dataclass(frozen=True, slots=True)
class Result:
    response: RefreshResponse = field(repr=False)
    session_id: str = field(repr=False)
    remember_me: bool


@errors("LOGIN_DISABLED", "CSRF_INVALID", "INVALID_TOKEN", "USER_NOT_FOUND")
@inject
async def refresh(
    data: Input,
    *,
    operation: RefreshToken,
    transactions: Transactions,
    access: AccessSettings,
) -> Result:
    access.require_login()
    result = await transactions.execute(operation, data)
    return Result(
        RefreshResponse.model_validate(result, from_attributes=True),
        result.session_id,
        result.remember_me,
    )
