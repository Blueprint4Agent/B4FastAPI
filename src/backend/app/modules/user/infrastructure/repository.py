from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User as Row

from ..domain.entity import User
from ..exceptions import DuplicateEmail
from ..repository import UserRepository


def snapshot(row: Row) -> User:
    return User(
        row.id,
        row.email,
        row.name,
        row.role,
        row.created_at,
        row.is_verified,
        row.profile_image_url,
        row.keyboard_shortcuts,
        row.bio,
        row.location,
    )


class SqlUserRepository(UserRepository):
    def __init__(self, db: AsyncSession):
        self._db = db

    async def create(self, email: str, name: str, *, verified: bool) -> User:
        if await self._db.scalar(select(Row.id).where(Row.email == email)) is not None:
            raise DuplicateEmail()
        row = Row(email=email, name=name, is_verified=verified)
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return snapshot(row)

    async def active(self, user_id: int) -> User | None:
        row = await self._db.scalar(select(Row).where(Row.id == user_id, Row.is_active.is_(True)))
        return snapshot(row) if row else None

    async def is_active_for_change(self, user_id: int) -> bool:
        # SQLite ignores FOR UPDATE. Acquire the write reservation before reading.
        if self._db.get_bind().dialect.name == "sqlite":
            await self._db.execute(text("BEGIN IMMEDIATE"))
        return (
            await self._db.scalar(
                select(Row.id).where(Row.id == user_id, Row.is_active.is_(True)).with_for_update()
            )
            is not None
        )
