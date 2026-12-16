from datetime import UTC, datetime

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.domain.directory import AccountSummary, DirectoryPage
from app.infrastructure.database.interface import CurrentSession, OpenSession
from app.modules.user.common.infrastructure.schema import User
from app.modules.user.directory.infrastructure.schema import RoleChangeAudit

from ..interface import NotificationRecipient
from ..repository import DirectoryRepository


class SqlDirectoryRepository(DirectoryRepository):
    def __init__(
        self,
        session: CurrentSession,
        connection: OpenSession,
    ):
        self._session = session
        self._connection = connection

    async def demo_accounts(self) -> list[AccountSummary]:
        rows = await self._session().execute(
            select(User.id, User.role, User.is_active, User.is_verified, User.created_at).order_by(
                User.id.desc()
            )
        )
        return [dict(row) for row in rows.mappings()]

    async def contacts(self, user_ids: tuple[int, ...]) -> dict[int, tuple[str, str]]:
        if not user_ids:
            return {}
        rows = await self._session().execute(
            select(User.id, User.name, User.email).where(User.id.in_(user_ids))
        )
        return {uid: (name, email) for uid, name, email in rows}

    async def active_admin_ids(self) -> tuple[int, ...]:
        return tuple(
            await self._session().scalars(
                select(User.id).where(User.role == "admin", User.is_active.is_(True))
            )
        )

    async def notification_recipient(self, user_id: int) -> NotificationRecipient | None:
        async with self._connection() as db:
            result = await db.execute(
                select(User.name, User.email).where(User.id == user_id, User.is_active.is_(True))
            )
            row = result.mappings().first()
            return dict(row) if row else None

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
