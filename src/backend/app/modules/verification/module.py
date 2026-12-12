from .exceptions import InvalidPasswordCode
from .interface import VerificationModule
from .repository import VerificationRepository


class VerificationModuleImpl(VerificationModule):
    def __init__(self, repository: VerificationRepository):
        self._repository = repository

    async def issue(self, user_id: int) -> str:
        return await self._repository.issue(user_id)

    async def consume_password_code(self, user_id: int, code: str) -> None:
        if not await self._repository.consume_password_code(user_id, code):
            raise InvalidPasswordCode()
