from .domain.entity import User
from .exceptions import InvalidCredentials
from .interface import UserModule
from .repository import UserRepository


class UserModuleImpl(UserModule):
    def __init__(self, repository: UserRepository):
        self._repository = repository

    async def create(self, email: str, name: str, *, verified: bool) -> User:
        return await self._repository.create(email, name, verified=verified)

    async def active(self, user_id: int) -> User | None:
        return await self._repository.active(user_id)

    async def ensure_active(self, user_id: int) -> None:
        if not await self._repository.is_active_for_change(user_id):
            raise InvalidCredentials()

    def ensure_login(self, user: User, verification_required: bool) -> None:
        user.ensure_login(verification_required)
