from typing import Protocol


class APIKeyGenerator(Protocol):
    def generate(self, size: int) -> str: ...
