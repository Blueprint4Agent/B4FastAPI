from dataclasses import dataclass, field
from typing import Protocol

from app.common.domain.text import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH

from ..exceptions import InvalidPassword


class PasswordHasher(Protocol):
    async def hash(self, password: str) -> str: ...
    async def verify(self, password: str, digest: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class Password:
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        value = self.value
        if (
            not isinstance(value, str)
            or not PASSWORD_MIN_LENGTH <= len(value) <= PASSWORD_MAX_LENGTH
        ):
            raise InvalidPassword(
                f"Password must be between {PASSWORD_MIN_LENGTH} and {PASSWORD_MAX_LENGTH} characters."
            )
        if not any(char.isupper() for char in value):
            raise InvalidPassword("Password must include at least one uppercase letter.")
        if not any(char.isdigit() for char in value):
            raise InvalidPassword("Password must include at least one number.")
        if not any(not char.isalnum() for char in value):
            raise InvalidPassword("Password must include at least one symbol.")
        if any(char.isspace() for char in value):
            raise InvalidPassword("Password cannot contain spaces.")
