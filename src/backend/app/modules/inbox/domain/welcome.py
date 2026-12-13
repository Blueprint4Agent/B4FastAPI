from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Welcome:
    brand: str

    @property
    def title(self) -> str:
        return f"Welcome to {self.brand}"

    @property
    def body(self) -> str:
        return f"Your account is ready. Welcome to {self.brand}."
