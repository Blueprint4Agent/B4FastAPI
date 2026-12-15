import unicodedata
from dataclasses import dataclass

from ..exceptions import InvalidNickname


@dataclass(frozen=True, slots=True)
class Nickname:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise InvalidNickname()
        # Reject line breaks and controls before collapsing ordinary space separators.
        if any(char.isspace() and unicodedata.category(char) != "Zs" for char in self.value):
            raise InvalidNickname()
        value = unicodedata.normalize("NFC", " ".join(self.value.split()))
        if not 2 <= len(value) <= 50:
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
