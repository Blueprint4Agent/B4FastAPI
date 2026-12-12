from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Renewal:
    user_id: int
    session_id: str = field(repr=False)
    refresh_token: str = field(repr=False)
    remember_me: bool


class SessionModule(Protocol):
    def issue(self, user_id: int, email: str) -> tuple[str, str]: ...
    async def store(self, user_id: int, session_id: str, token: str, remember: bool) -> None: ...
    async def create(
        self, user_id: int, email: str, session_id: str, remember: bool
    ) -> tuple[str, str]: ...
    async def authenticate_refresh(
        self,
        session_id: str,
        token: str | None,
        user_id: int | None,
        *,
        uses_cookies: bool,
        csrf: str | None,
    ) -> Renewal: ...
    async def refresh(self, renewal: Renewal, email: str) -> str: ...
    async def bootstrap_csrf(self, session_id: str, token: str | None) -> str: ...
    async def revoke_all(self, user_id: int) -> None: ...
