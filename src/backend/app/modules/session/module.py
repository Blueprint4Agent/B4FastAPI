from app.common.logging import get_logger

from .domain.entity import Session
from .domain.policy import SessionPolicy
from .domain.token import TokenProvider
from .exceptions import InvalidAccessToken, InvalidCsrf, InvalidSession, MissingRefreshCredentials
from .interface import IssuedSession, RefreshCredentials, Renewal, SessionModule
from .repository import SessionRepository

logger = get_logger(__name__)


class SessionModuleImpl(SessionModule):
    def __init__(self, repository: SessionRepository, tokens: TokenProvider):
        self._repository = repository
        self._tokens = tokens

    def issue_access_token(self, user_id: int, email: str) -> str:
        return self._tokens.access_token(subject=str(user_id), email=email)

    def authenticate(self, access_token: str) -> int:
        user_id = self._tokens.subject(access_token)
        if user_id is None:
            raise InvalidAccessToken()
        return user_id

    def issue(self, user_id: int, email: str) -> IssuedSession:
        access, refresh = self._tokens.issue(user_id, email)
        return IssuedSession(
            session_id=self._tokens.session_id(), refresh_token=refresh, access_token=access
        )

    async def store(self, user_id: int, session_id: str, token: str, remember: bool) -> None:
        await self._repository.store(user_id, session_id, token, remember)

    async def revoke_all(self, user_id: int) -> None:
        await self._repository.revoke_all(user_id)

    def issue_refresh(self) -> RefreshCredentials:
        return RefreshCredentials(
            session_id=self._tokens.session_id(), refresh_token=self._tokens.refresh_token()
        )

    async def _verified(self, session_id: str, token: str | None, user_id: int | None) -> Session:
        if not session_id or not token:
            raise InvalidSession()
        session = await self._repository.find(session_id)
        if session is None:
            raise InvalidSession()
        session.ensure_refreshable(token, user_id)
        return session

    async def authenticate_refresh(
        self,
        session_id: str | None,
        token: str | None,
        user_id: int | None,
        *,
        cookie_session_id: str | None = None,
        cookie_token: str | None = None,
        csrf: str | None,
    ) -> Renewal:
        session_id, token, uses_cookies = SessionPolicy.refresh_credentials(
            session_id, token, cookie_session_id, cookie_token
        )
        if uses_cookies:
            SessionPolicy.require_csrf(await self._repository.csrf(session_id), csrf)
        if not session_id or not token:
            raise MissingRefreshCredentials()
        session = await self._verified(session_id, token, user_id)
        return Renewal(session.user_id, session_id, session.refresh_token, session.remember_me)

    async def refresh(self, renewal: Renewal, email: str) -> str:
        access = self._tokens.access_token(str(renewal.user_id), email)
        expected = Session(renewal.user_id, renewal.refresh_token, renewal.remember_me)
        if not await self._repository.renew(renewal.session_id, expected):
            raise InvalidSession()
        return access

    async def bootstrap_csrf(
        self, session_id: str, token: str | None, *, requested: bool = True
    ) -> str:
        if not requested:
            raise InvalidCsrf()
        await self._verified(session_id, token, None)
        proof = await self._repository.get_or_create_csrf(session_id)
        if proof is None:
            raise InvalidSession()
        return proof

    async def cleanup_deleted(self, user_id: int) -> None:
        try:
            await self.revoke_all(user_id)
        except Exception:
            logger.exception("Deleted account session cleanup failed (user_id=%s).", user_id)
