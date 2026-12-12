from .domain.token import TokenProvider
from .interface import SessionModule
from .repository import SessionRepository


class SessionModuleImpl(SessionModule):
    def __init__(self, repository: SessionRepository, tokens: TokenProvider):
        self._repository = repository
        self._tokens = tokens

    def issue(self, user_id: int, email: str) -> tuple[str, str]:
        return self._tokens.issue(user_id, email)

    async def store(self, user_id: int, session_id: str, token: str, remember: bool) -> None:
        await self._repository.store(user_id, session_id, token, remember)

    async def revoke_all(self, user_id: int) -> None:
        await self._repository.revoke_all(user_id)
