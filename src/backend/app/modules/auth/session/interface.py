from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Renewal:
    user_id: int
    session_id: str = field(repr=False)
    refresh_token: str = field(repr=False)
    remember_me: bool


@dataclass(frozen=True, slots=True)
class RefreshCredentials:
    session_id: str = field(repr=False)
    refresh_token: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class IssuedSession(RefreshCredentials):
    access_token: str = field(repr=False)


class SessionModule(Protocol):
    def issue_access_token(self, user_id: int, email: str) -> str: ...
    def authenticate(self, access_token: str) -> int: ...
    def issue(self, user_id: int, email: str) -> IssuedSession: ...
    async def store(self, user_id: int, session_id: str, token: str, remember: bool) -> None: ...
    def issue_refresh(self) -> RefreshCredentials: ...
    async def authenticate_refresh(
        self,
        session_id: str | None,
        token: str | None,
        user_id: int | None,
        *,
        cookie_session_id: str | None = None,
        cookie_token: str | None = None,
        csrf: str | None,
    ) -> Renewal: ...
    async def refresh(self, renewal: Renewal, email: str) -> str: ...
    async def bootstrap_csrf(
        self, session_id: str, token: str | None, *, requested: bool = True
    ) -> str: ...
    async def revoke_all(self, user_id: int) -> None: ...

    async def cleanup_deleted(self, user_id: int) -> None: ...
