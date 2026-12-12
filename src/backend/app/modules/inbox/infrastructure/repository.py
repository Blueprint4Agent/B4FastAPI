from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inbox import InboxNotification

from ..repository import InboxRepository


class SqlInboxRepository(InboxRepository):
    def __init__(self, session: Callable[[], AsyncSession]):
        self._session = session

    @property
    def _db(self) -> AsyncSession:
        return self._session()

    async def add_welcome(self, user_id: int, title: str, body: str) -> None:
        self._db.add(
            InboxNotification(
                user_id=user_id,
                kind="welcome",
                title=title[:160],
                body=body[:2000],
                action_path="/home",
            )
        )
