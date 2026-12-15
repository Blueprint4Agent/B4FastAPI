from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AuthorizationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    role: str
    permission: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class AuthorizeUser(BaseUseCase[Input, Output]):
    def __init__(self, authorization: AuthorizationModule):
        self._authorization = authorization

    async def execute(self, data: Input) -> Output:
        self._authorization.authorize(role=data.role, permission=data.permission)
        return Output()


@errors("INSUFFICIENT_ROLE")
@inject
async def authorize(role: str, permission: str, *, operation: AuthorizeUser) -> None:
    await operation.execute(Input(role, permission))


@inject
def require_principal(
    *, present: bool, session_only: bool = False, authorization: AuthorizationModule
) -> None:
    authorization.require_principal(present=present, session_only=session_only)
