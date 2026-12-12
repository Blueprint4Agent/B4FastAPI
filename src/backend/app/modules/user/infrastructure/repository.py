from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User as Row

from ..domain.entity import Registration, User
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
        row.is_active,
    )


class SqlUserRepository(UserRepository):
    def __init__(self, db: AsyncSession, *, for_change: bool = False):
        self._for_change = for_change
        self._db = db

    async def exists_by_email(self, email: str) -> bool:
        return await self._db.scalar(select(Row.id).where(Row.email == email)) is not None

    async def create(self, registration: Registration) -> User:
        row = Row(
            email=registration.email, name=registration.name, is_verified=registration.verified
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return snapshot(row)

    async def find_by_id(self, user_id: int) -> User | None:
        query = select(Row).where(Row.id == user_id)
        if self._for_change:
            # SQLite ignores FOR UPDATE. Reserve the write before the first read.
            if self._db.get_bind().dialect.name == "sqlite":
                await self._db.execute(text("BEGIN IMMEDIATE"))
            else:
                query = query.with_for_update()
        row = await self._db.scalar(query)
        return snapshot(row) if row else None
