from typing import Protocol


class TokenProvider(Protocol):
    def issue(self, user_id: int, email: str) -> tuple[str, str]: ...
