import re
from dataclasses import dataclass, field

from app.common.exceptions import InvalidField


class InvalidEmail(InvalidField):
    field = "email"


@dataclass(frozen=True, slots=True)
class Email:
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if len(self.value) > 255 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", self.value):
            raise InvalidEmail("Enter a valid email address of at most 255 characters.")
