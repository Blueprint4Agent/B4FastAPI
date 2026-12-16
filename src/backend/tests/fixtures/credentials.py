from sqlalchemy import select

from app.infrastructure.database.provider import get_db
from app.modules.auth.credential.infrastructure.schema import Credential


async def stored_digest(user_id: int) -> str | None:
    async with get_db() as db:
        return await db.scalar(
            select(Credential.password_hash).where(Credential.user_id == user_id)
        )
