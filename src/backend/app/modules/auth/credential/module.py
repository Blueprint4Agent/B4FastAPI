from .domain.entity import Credential
from .domain.password import Password, PasswordHasher
from .exceptions import InvalidCredentials, MissingCredential, StaleCredential
from .interface import CredentialModule, PasswordChange, PasswordWrite
from .repository import CredentialRepository


class CredentialModuleImpl(CredentialModule):
    def __init__(self, repository: CredentialRepository, hasher: PasswordHasher):
        self._repository = repository
        self._hasher = hasher

    def prepare_create(self, password: str) -> PasswordWrite:
        new = Password(password)

        async def create(user_id: int) -> None:
            digest = await self._hasher.hash(new.value)
            await self._repository.add(Credential(user_id, digest))

        return create

    async def authenticate(self, user_id: int | None, password: str) -> int | None:
        candidate = Password(password)
        if user_id is None:
            return None
        current = await self._repository.find(user_id)
        if current is None or not await current.matches(candidate, self._hasher):
            return None
        return current.user_id

    async def _current(self, user_id: int) -> Credential:
        current = await self._repository.find(user_id)
        if current is None:
            raise InvalidCredentials()
        return current

    async def password_owner(self, user_id: int) -> int:
        return (await self._current(user_id)).user_id

    async def prepare_change(self, user_id: int, password: str) -> PasswordChange:
        current = await self._current(user_id)
        new = Password(password)

        async def change() -> None:
            digest = await self._hasher.hash(new.value)
            if not await self._repository.replace(current, digest):
                raise StaleCredential()

        return change

    def prepare_reset(self, password: str) -> PasswordWrite:
        new = Password(password)

        async def reset(user_id: int) -> None:
            current = await self._repository.find(user_id)
            if current is None:
                raise MissingCredential()
            digest = await self._hasher.hash(new.value)
            if not await self._repository.replace(current, digest):
                raise MissingCredential()

        return reset

    async def has_record(self, user_id: int) -> bool:
        return await self._repository.has_record(user_id)

    async def has_password(self, user_id: int) -> bool:
        return await self._repository.has_password(user_id)
