from dataclasses import dataclass, field

from ..exceptions import InvalidSession
from .policy import SessionPolicy


@dataclass(frozen=True, slots=True)
class Session:
    user_id: int
    refresh_token: str = field(repr=False)
    remember_me: bool

    def ensure_refreshable(self, token: str | None, user_id: int | None) -> None:
        if user_id is not None and user_id != self.user_id:
            raise InvalidSession()
        SessionPolicy.require_refresh(self.refresh_token, token)
