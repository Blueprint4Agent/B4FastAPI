import re
from dataclasses import dataclass, field
from typing import ClassVar

from app.common.exceptions import InvalidField


class InvalidEmail(InvalidField):
    field = "email"


@dataclass(frozen=True, slots=True)
class Email:
    MAX_LENGTH: ClassVar[int] = 255
    PATTERN: ClassVar[str] = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.value, str)
            or len(self.value) > self.MAX_LENGTH
            or not re.fullmatch(self.PATTERN, self.value)
        ):
            raise InvalidEmail(
                f"Enter a valid email address of at most {self.MAX_LENGTH} characters."
            )

    @classmethod
    def parse(cls, value: "Email | str") -> "Email":
        """Keep validated values intact and validate raw non-HTTP inputs."""
        return value if isinstance(value, cls) else cls(value)
