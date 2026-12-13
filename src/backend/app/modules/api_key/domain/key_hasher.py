from typing import Protocol


class APIKeyHasher(Protocol):
    def digest(self, raw: str) -> str: ...
