from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AuthorizationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    token_user_id: int
    api_key_user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class VerifyCredentialOwners(BaseUseCase[Input, Output]):
    def __init__(self, authorization: AuthorizationModule):
        self._authorization = authorization

    async def execute(self, data: Input) -> Output:
        self._authorization.verify_credential_owners(
            token_user_id=data.token_user_id, api_key_user_id=data.api_key_user_id
        )
        return Output()


@errors("API_KEY_USER_MISMATCH")
@inject
async def verify_owners(
    token_user_id: int, api_key_user_id: int, *, operation: VerifyCredentialOwners
) -> None:
    await operation.execute(Input(token_user_id, api_key_user_id))
