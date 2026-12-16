from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.domain.directory import LoginRecord
from app.common.domain.email import Email
from app.infrastructure.database.interface import CurrentSession

from ..exceptions import IdentityConflict
from ..repository import IdentityRepository
from .schema import AuthIdentity as Row


class SqlIdentityRepository(IdentityRepository):
    def __init__(self, session: CurrentSession):
        self._session = session

    @property
    def _db(self) -> AsyncSession:
        return self._session()

    async def login_rows(self, user_ids: tuple[int, ...]) -> list[dict]:
        if not user_ids:
            return []
        rows = await self._db.execute(
            select(Row.user_id, Row.provider, Row.last_login_at).where(Row.user_id.in_(user_ids))
        )
        return [dict(row) for row in rows.mappings()]

    async def register_bootstrap(self, user_id: int, email: str) -> None:
        self._db.add(Row(user_id=user_id, provider="bootstrap", identifier=email))
        await self._db.flush()

    async def demo_logins(self) -> list[LoginRecord]:
        rows = await self._db.execute(select(Row.user_id, Row.provider, Row.last_login_at))
        return [dict(row) for row in rows.mappings()]

    async def register_email(self, user_id: int, email: Email) -> None:
        self._db.add(Row(user_id=user_id, provider="email", identifier=email.value))

    async def resolve_email(self, email: Email) -> int | None:
        return await self.resolve("email", email.value)

    async def resolve(self, provider: str, identifier: str) -> int | None:
        return await self._db.scalar(
            select(Row.user_id).where(Row.provider == provider, Row.identifier == identifier)
        )

    async def record_login(
        self, user_id: int, provider: str, identifier: str, ip: str, agent: str | None
    ) -> bool:
        result = await self._db.execute(
            update(Row)
            .where(Row.user_id == user_id, Row.provider == provider, Row.identifier == identifier)
            .values(last_login_at=datetime.now(UTC), last_login_ip=ip, last_login_user_agent=agent)
        )
        return result.rowcount == 1

    async def providers(self, user_id: int) -> tuple[str, ...]:
        return tuple(await self._db.scalars(select(Row.provider).where(Row.user_id == user_id)))

    async def link(
        self, user_id: int, provider: str, identifier: str, ip: str, agent: str | None
    ) -> None:
        row = Row(
            user_id=user_id,
            provider=provider,
            identifier=identifier,
            last_login_at=datetime.now(UTC),
            last_login_ip=ip,
            last_login_user_agent=agent,
        )
        self._db.add(row)
        try:
            await self._db.flush([row])
        except IntegrityError as error:
            raise IdentityConflict() from error

    async def has_provider(self, user_id: int, provider: str) -> bool:
        identity = select(Row.id).where(Row.user_id == user_id, Row.provider == provider)
        return bool(await self._db.scalar(select(identity.exists())))
