from .exceptions import InvalidEmailLink, InvalidPasswordCode, InvalidResetLink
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

    async def issue_reset(self, user_id: int) -> str:
        return await self._repository.issue_reset(user_id)

    async def consume_email(self, token: str) -> int:
        user_id = await self._repository.consume_email(token)
        if user_id is None:
            raise InvalidEmailLink()
        return user_id

    async def consume_reset(self, token: str) -> int:
        user_id = await self._repository.consume_reset(token)
        if user_id is None:
            raise InvalidResetLink()
        return user_id

    async def clear(self, user_id: int) -> None:
        await self._repository.clear(user_id)
