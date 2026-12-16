import unicodedata
from dataclasses import dataclass

from app.common.domain.text import NICKNAME_MAX_LENGTH, NICKNAME_MIN_LENGTH, normalize_nickname

from ..exceptions import InvalidNickname


@dataclass(frozen=True, slots=True)
class Nickname:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise InvalidNickname()
        value = normalize_nickname(self.value)
        if not NICKNAME_MIN_LENGTH <= len(value) <= NICKNAME_MAX_LENGTH:
            raise InvalidNickname()

        has_content = False
        after_letter = False
        for char in value:
            if char.isalpha() or char.isdecimal():
                has_content = True
                after_letter = char.isalpha()
            elif char in " _-.'":
                after_letter = False
            elif after_letter and unicodedata.category(char) in {"Mn", "Mc"}:
                # Preserve combining vowel signs and accents, excluding variation selectors.
                if unicodedata.name(char, "").startswith("VARIATION SELECTOR"):
                    raise InvalidNickname()
            else:
                raise InvalidNickname()
        if not has_content:
            raise InvalidNickname()
        object.__setattr__(self, "value", value)
