from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError

from app.infrastructure.database.interface import CurrentSession
from app.modules.auth.identity.infrastructure.schema import AuthIdentity
from app.modules.user.common.infrastructure.schema import User

from ..interface import UserDirectoryQueryFailed, UserDirectoryQueryRepository
from ..model import UserDirectoryItem, UserDirectoryPage


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class SqlUserDirectoryQueryRepository(UserDirectoryQueryRepository):
    def __init__(self, session: CurrentSession):
        self._session = session

    async def list_users(
        self, *, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> UserDirectoryPage:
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

        # Count matching users and global statistics even for an out-of-range page.
        counts_query = select(
            func.count(User.id).filter(*filters).label("total"),
            func.count(User.id).label("total_users"),
            func.count(User.id).filter(User.is_active.is_(True)).label("active_users"),
            func.count(User.id).filter(User.role == "admin").label("admin_users"),
            func.count(User.id).filter(User.role == "manager").label("manager_users"),
        )

        # Only users determine membership and order. Linked identities must not consume page slots.
        users = (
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
            .subquery()
        )
        page_query = (
            select(users, AuthIdentity.provider, AuthIdentity.last_login_at)
            .outerjoin(AuthIdentity, AuthIdentity.user_id == users.c.id)
            .order_by(users.c.id.desc())
        )
        db = self._session()
        try:
            counts = await db.execute(counts_query)
            rows = await db.execute(page_query)
        except SQLAlchemyError as error:
            raise UserDirectoryQueryFailed() from error

        summary = dict(counts.mappings().one())
        total = summary.pop("total")
        items: dict[int, UserDirectoryItem] = {}
        for row in rows:
            if row.id not in items:
                items[row.id] = UserDirectoryItem(
                    id=row.id,
                    email=row.email,
                    name=row.name,
                    role=row.role,
                    is_active=row.is_active,
                    is_verified=row.is_verified,
                    created_at=_aware(row.created_at),
                    login_providers=[],
                    last_login_at=None,
                )
            item = items[row.id]
            if row.provider is not None:
                item["login_providers"].append(row.provider)
            if row.last_login_at is not None:
                at = _aware(row.last_login_at)
                if item["last_login_at"] is None or at > item["last_login_at"]:
                    item["last_login_at"] = at
        for item in items.values():
            item["login_providers"].sort()
        return UserDirectoryPage(
            items=list(items.values()), total=total, page=page, page_size=page_size, summary=summary
        )
