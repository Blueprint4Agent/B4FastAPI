from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Welcome:
    brand: str

    @property
    def title(self) -> str:
        return f"Welcome to {self.brand}"

    @property
    def body(self) -> str:
        return f"Your account is ready. Welcome to {self.brand}."


class WelcomeMessage(Protocol):
    @property
    def title(self) -> str: ...
    @property
    def body(self) -> str: ...
