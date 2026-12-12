from typing import Protocol


class AccessTokenIssuer(Protocol):
    def access_token(self, subject: str, email: str) -> str: ...


class TokenProvider(Protocol):
    def issue(self, user_id: int, email: str) -> tuple[str, str]: ...
