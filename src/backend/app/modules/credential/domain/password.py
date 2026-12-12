from dataclasses import dataclass, field
from typing import Protocol

from .policy import CredentialPolicy


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password: str, digest: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class NewPassword:
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        CredentialPolicy.validate_password(self.value)
