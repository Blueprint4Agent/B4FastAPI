from dataclasses import dataclass

from ..exceptions import InvalidAPIKeyName


@dataclass(frozen=True, slots=True)
class APIKeyName:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise InvalidAPIKeyName()
        name = self.value.strip()
        if not 1 <= len(name) <= 100:
            raise InvalidAPIKeyName()
        object.__setattr__(self, "value", name)
