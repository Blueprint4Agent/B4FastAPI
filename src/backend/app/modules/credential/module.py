from .domain.entity import Credential
from .domain.password import PasswordHasher
from .exceptions import InvalidCredentials, StaleCredential
from .interface import CredentialModule
from .repository import CredentialRepository


class CredentialModuleImpl(CredentialModule):
    def __init__(self, repository: CredentialRepository, hasher: PasswordHasher):
        self._repository = repository
        self._hasher = hasher

    async def create(self, user_id: int, password: str) -> None:
        await self._repository.add(Credential(user_id, self._hasher.hash(password)))

    async def verify(self, user_id: int, password: str) -> bool:
        current = await self._repository.find(user_id)
        return current is not None and current.matches(password, self._hasher)

    async def require(self, user_id: int) -> Credential:
        current = await self._repository.find(user_id)
        if not current:
            raise InvalidCredentials()
        return current

    async def change(self, current: Credential, password: str) -> None:
        if not await self._repository.replace(current, self._hasher.hash(password)):
            raise StaleCredential()
