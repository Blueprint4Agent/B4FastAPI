from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.interface import CurrentSession

from ..domain.entity import Credential
from ..repository import CredentialRepository
from .schema import Credential as Row


class SqlCredentialRepository(CredentialRepository):
    def __init__(self, session: CurrentSession):
        self._session = session

    @property
    def _db(self) -> AsyncSession:
        return self._session()

    async def add(self, credential: Credential) -> None:
        self._db.add(Row(user_id=credential.user_id, password_hash=credential.digest))

    async def find(self, user_id: int) -> Credential | None:
        digest = await self._db.scalar(select(Row.password_hash).where(Row.user_id == user_id))
        return Credential(user_id, digest) if digest else None

    async def replace(self, current: Credential, digest: str) -> bool:
        result = await self._db.execute(
            update(Row)
            .where(Row.user_id == current.user_id, Row.password_hash == current.digest)
            .values(password_hash=digest)
        )
        return result.rowcount == 1

    async def has_record(self, user_id: int) -> bool:
        return await self._db.scalar(select(Row.user_id).where(Row.user_id == user_id)) is not None

    async def has_password(self, user_id: int) -> bool:
        query = select(Row.user_id).where(Row.user_id == user_id, Row.password_hash != "")
        return await self._db.scalar(query) is not None
