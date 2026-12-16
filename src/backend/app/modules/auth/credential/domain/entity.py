from dataclasses import dataclass, field

from .password import Password, PasswordHasher


@dataclass(frozen=True, slots=True)
class Credential:
    user_id: int
    digest: str = field(repr=False)

    async def matches(self, password: Password, hasher: PasswordHasher) -> bool:
        return await hasher.verify(password.value, self.digest)
