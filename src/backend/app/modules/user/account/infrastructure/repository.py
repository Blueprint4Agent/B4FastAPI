from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.domain.email import Email
from app.common.domain.photo import PhotoReference
from app.infrastructure.database.interface import CurrentSession
from app.modules.user.common.infrastructure.schema import User as Row

from ..domain.entity import OAuthRegistration, Registration, User
from ..repository import AccountChangeRepository, AccountRepository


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


class SqlAccountRepository(AccountRepository):
    def __init__(self, session: CurrentSession, *, for_change: bool = False):
        self._for_change = for_change
        self._session = session

    @property
    def _db(self) -> AsyncSession:
        return self._session()

    async def reserve_bootstrap(self, email: str, name: str) -> tuple[User | None, bool]:
        db = self._db
        # SQLite needs a real outer transaction before a savepoint.
        if db.get_bind().dialect.name == "sqlite":
            await db.execute(text("BEGIN IMMEDIATE"))
        query = select(Row).where(Row.email == email).with_for_update()
        row = await db.scalar(query)
        if row is None:
            try:
                async with db.begin_nested():
                    row = Row(email=email, name=name, role="admin", is_verified=True)
                    db.add(row)
                    await db.flush()
                return snapshot(row), True
            except IntegrityError:
                # A concurrent startup may have won the unique email reservation.
                row = await db.scalar(query)
                if row is None:
                    raise
        return (snapshot(row) if row.is_active else None), False

    async def exists_by_email(self, email: Email) -> bool:
        return await self._db.scalar(select(Row.id).where(Row.email == email.value)) is not None

    async def create(self, registration: Registration | OAuthRegistration) -> User:
        row = Row(
            email=registration.email.value,
            name=registration.name.value,
            is_verified=registration.verified,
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

    async def activate_email(self, user_id: int) -> User | None:
        # Recheck eligibility on the write if the account changed after lookup.
        row = await self._db.scalar(
            update(Row)
            .where(Row.id == user_id, Row.is_active.is_(True), Row.is_verified.is_(False))
            .values(is_verified=True)
            .returning(Row)
        )
        return snapshot(row) if row else None

    async def find_for_deletion(self, user_id: int) -> User | None:
        # Serialize with role changes before checking the remaining administrators.
        dialect = self._db.get_bind().dialect.name
        if dialect == "sqlite":
            await self._db.execute(text("BEGIN IMMEDIATE"))
        elif dialect == "postgresql":
            await self._db.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
        row = await self._db.scalar(select(Row).where(Row.id == user_id).with_for_update())
        return snapshot(row) if row else None

    async def has_other_admin(self, user_id: int) -> bool:
        query = select(Row.id).where(
            Row.id != user_id, Row.role == "admin", Row.is_active.is_(True)
        )
        return await self._db.scalar(query.limit(1)) is not None

    async def delete(self, user_id: int) -> PhotoReference | None:
        row = await self._db.get_one(Row, user_id)
        photo = row.profile_photo
        await self._db.delete(row)
        return photo

    async def find_by_email(self, email: Email) -> User | None:
        row = await self._db.scalar(select(Row).where(Row.email == email.value))
        return snapshot(row) if row else None


class SqlAccountChangeRepository(SqlAccountRepository, AccountChangeRepository):
    def __init__(self, session: CurrentSession):
        super().__init__(session, for_change=True)
