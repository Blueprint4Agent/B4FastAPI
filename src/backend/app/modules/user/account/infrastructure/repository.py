from datetime import UTC, datetime

from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.domain.directory import DirectoryPage
from app.infrastructure.database.interface import CurrentSession, OpenSession
from app.modules.user.common.infrastructure.schema import RoleChangeAudit, User

from ..interface import NotificationRecipient, ProfileChanges, ProfileInfo
from ..repository import AccountRepository


def _profile(row: User) -> ProfileInfo:
    return dict(
        id=row.id,
        email=row.email,
        name=row.name,
        role=row.role,
        profile_image_url=row.profile_image_url,
        keyboard_shortcuts=row.keyboard_shortcuts,
        bio=row.bio,
        location=row.location,
        is_verified=row.is_verified,
        created_at=row.created_at,
    )


class SqlAccountRepository(AccountRepository):
    def __init__(
        self,
        session: CurrentSession,
        connection: OpenSession,
    ):
        self._session = session
        self._connection = connection

    async def notification_recipient(self, user_id: int) -> NotificationRecipient | None:
        async with self._connection() as db:
            result = await db.execute(
                select(User.name, User.email).where(User.id == user_id, User.is_active.is_(True))
            )
            row = result.mappings().first()
            return dict(row) if row else None

    async def profile(self, user_id: int) -> ProfileInfo | None:
        row = await self._session().scalar(
            select(User).where(User.id == user_id, User.is_active.is_(True))
        )
        return _profile(row) if row else None

    async def update_profile(self, user_id: int, changes: ProfileChanges) -> ProfileInfo | None:
        db = self._session()
        row = await db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
        if row is None:
            return None
        for key in ("name", "profile_image_url", "keyboard_shortcuts", "bio", "location"):
            if key in changes and (key != "name" or changes[key] is not None):
                setattr(row, key, changes[key])
        row.updated_at = datetime.now(UTC)
        await db.flush()
        return _profile(row)

    async def reserve_bootstrap(self, email: str, name: str) -> tuple[ProfileInfo | None, bool]:
        db = self._session()
        # SQLite needs a real outer transaction before a savepoint.
        if db.get_bind().dialect.name == "sqlite":
            await db.execute(text("BEGIN IMMEDIATE"))
        query = select(User).where(User.email == email).with_for_update()
        row = await db.scalar(query)
        if row is None:
            try:
                async with db.begin_nested():
                    row = User(email=email, name=name, role="admin", is_verified=True)
                    db.add(row)
                    await db.flush()
                return _profile(row), True
            except IntegrityError:
                # A concurrent startup may have won the unique email reservation.
                row = await db.scalar(query)
                if row is None:
                    raise
        return (_profile(row) if row.is_active else None), False

    async def set_operator_role(
        self, email: str, role: str, *, operator: str = "operator"
    ) -> tuple[int, str, str]:
        """Serialize operator changes and preserve at least one existing active admin."""
        async with self._connection() as db:
            dialect = db.bind.dialect.name
            if dialect == "sqlite":
                await db.execute(text("BEGIN IMMEDIATE"))
            elif dialect == "postgresql":
                await db.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
            else:
                raise ValueError("Role management supports SQLite and PostgreSQL only.")
            user = await db.scalar(select(User).where(User.email == email))
            if user is None or not user.is_active:
                raise ValueError(
                    "Active user not found; create the account before assigning a role."
                )
            previous = user.role
            if previous == "admin" and role != "admin":
                admins = await db.scalar(
                    select(func.count(User.id)).where(
                        User.role == "admin", User.is_active.is_(True)
                    )
                )
                if admins <= 1:
                    raise ValueError(
                        "Cannot demote the last active admin; promote another user first."
                    )
            if previous != role:
                db.add(
                    RoleChangeAudit(
                        target_user_id=user.id,
                        previous_role=previous,
                        new_role=role,
                        operator=operator,
                    )
                )
            user.role = role
            user.updated_at = datetime.now(UTC)
            await db.commit()
            return user.id, previous, role

    async def directory(
        self, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> DirectoryPage:
        filters = []
        if search:
            filters.append(
                or_(
                    User.email.icontains(search, autoescape=True),
                    User.name.icontains(search, autoescape=True),
                )
            )
        if role is not None:
            filters.append(User.role == role)
        if is_active is not None:
            filters.append(User.is_active.is_(is_active))

        db = self._session()
        total = await db.scalar(select(func.count(User.id)).where(*filters))
        result = await db.execute(
            select(
                User.id,
                User.email,
                User.name,
                User.role,
                User.is_active,
                User.is_verified,
                User.created_at,
            )
            .where(*filters)
            .order_by(User.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = []
        for row in result.mappings():
            item = dict(row)
            if item["created_at"].tzinfo is None:
                item["created_at"] = item["created_at"].replace(tzinfo=UTC)
            items.append(item)
        return dict(
            items=items,
            total=total or 0,
            page=page,
            page_size=page_size,
            summary=await self._stats(db),
        )

    async def role_stats(self) -> dict[str, int]:
        async with self._connection() as db:
            return await self._stats(db)

    async def _stats(self, db: AsyncSession) -> dict[str, int]:
        result = await db.execute(
            select(
                func.count(User.id).label("total_users"),
                func.count(User.id).filter(User.is_active.is_(True)).label("active_users"),
                func.count(User.id).filter(User.role == "admin").label("admin_users"),
                func.count(User.id).filter(User.role == "manager").label("manager_users"),
            )
        )
        return dict(result.mappings().one())
