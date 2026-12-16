from dataclasses import dataclass, field

from ..exceptions import InvalidVerificationCode


@dataclass(frozen=True, slots=True)
class VerificationCode:
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        code = self.value
        if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdigit():
            raise InvalidVerificationCode("Enter a six-digit verification code.")
