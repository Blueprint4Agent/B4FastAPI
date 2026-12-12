from dataclasses import dataclass, field

from .password import PasswordHasher


@dataclass(frozen=True, slots=True)
class Credential:
    user_id: int
    digest: str = field(repr=False)

    def matches(self, password: str, hasher: PasswordHasher) -> bool:
        return hasher.verify(password, self.digest)
