from collections.abc import Awaitable
from typing import Protocol


class AccessTokenIssuer(Protocol):
    def access_token(self, subject: str, email: str) -> str: ...


class AccessTokenVerifier(Protocol):
    def subject(self, token: str) -> int | None: ...


class SessionIdGenerator(Protocol):
    def session_id(self) -> str: ...


class TokenProvider(AccessTokenIssuer, AccessTokenVerifier, SessionIdGenerator, Protocol):
    def issue(self, user_id: int, email: str) -> tuple[str, str]: ...
    def refresh_token(self) -> str: ...


class TokenCleanup(Protocol):
    async def __call__(self, operation: Awaitable[object], user_id: int) -> None: ...
