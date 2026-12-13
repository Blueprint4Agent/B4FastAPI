from collections.abc import Callable
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import APIKey as Row

from ..domain.entity import APIKey, NewAPIKey
from ..exceptions import DuplicateKeyName, KeyCreationFailed
from ..repository import APIKeyRepository


def snapshot(row: Row) -> APIKey:
    return APIKey(
        row.id,
        row.name,
        row.key_prefix,
        row.created_at,
        row.request_count,
        row.last_used_at,
        row.expires_at,
        row.revoked_at,
    )


class SqlAPIKeyRepository(APIKeyRepository):
    def __init__(self, session: Callable[[], AsyncSession]):
        self._session = session

    async def record_use(self, digest: str, now: datetime) -> int | None:
        # Recheck availability on the write so concurrent requests cannot lose increments.
        statement = (
            update(Row)
            .where(
                Row.key_hash == digest,
                Row.revoked_at.is_(None),
                or_(Row.expires_at.is_(None), Row.expires_at > now),
            )
            .values(request_count=Row.request_count + 1, last_used_at=now)
            .returning(Row.user_id)
        )
        return await self._session().scalar(statement)

    async def add(self, key: NewAPIKey) -> APIKey:
        db = self._session()
        row = Row(
            user_id=key.user_id,
            name=key.name,
            key_prefix=key.key_prefix,
            key_hash=key.key_hash,
            expires_at=key.expires_at,
        )
        db.add(row)
        try:
            await db.flush()
        except IntegrityError as error:
            message = str(error.orig).lower()
            if "uq_api_keys_user_name" in message or "api_keys.user_id, api_keys.name" in message:
                raise DuplicateKeyName() from error
            raise KeyCreationFailed() from error
        await db.refresh(row)
        return snapshot(row)

    async def list_keys(self, user_id: int) -> tuple[APIKey, ...]:
        query = (
            select(Row).where(Row.user_id == user_id).order_by(Row.created_at.desc(), Row.id.desc())
        )
        return tuple(snapshot(row) for row in await self._session().scalars(query))

    async def set_enabled(
        self, user_id: int, key_id: int, enabled: bool, now: datetime
    ) -> APIKey | None:
        statement = (
            update(Row)
            .where(Row.id == key_id, Row.user_id == user_id)
            .values(revoked_at=None if enabled else func.coalesce(Row.revoked_at, now))
            .returning(Row)
        )
        row = await self._session().scalar(statement)
        return snapshot(row) if row else None

    async def delete(self, user_id: int, key_id: int) -> APIKey | None:
        statement = delete(Row).where(Row.id == key_id, Row.user_id == user_id).returning(Row)
        row = await self._session().scalar(statement)
        return snapshot(row) if row else None
