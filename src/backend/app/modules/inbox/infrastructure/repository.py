from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inbox import InboxNotification

from ..repository import InboxRepository


class SqlInboxRepository(InboxRepository):
    def __init__(self, db: AsyncSession):
        self._db = db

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
