from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import AuthIdentity as Row

from ..repository import IdentityRepository


class SqlIdentityRepository(IdentityRepository):
    def __init__(self, session: Callable[[], AsyncSession]):
        self._session = session

    @property
    def _db(self) -> AsyncSession:
        return self._session()

    async def register_email(self, user_id: int, email: str) -> None:
        self._db.add(Row(user_id=user_id, provider="email", identifier=email))

    async def resolve_email(self, email: str) -> int | None:
        return await self._db.scalar(
            select(Row.user_id).where(Row.provider == "email", Row.identifier == email)
        )

    async def record_login(
        self, user_id: int, email: str, ip: str, agent: str | None
    ) -> tuple[str, ...]:
        await self._db.execute(
            update(Row)
            .where(Row.user_id == user_id, Row.provider == "email", Row.identifier == email)
            .values(last_login_at=datetime.now(UTC), last_login_ip=ip, last_login_user_agent=agent)
        )
        return tuple(await self._db.scalars(select(Row.provider).where(Row.user_id == user_id)))
