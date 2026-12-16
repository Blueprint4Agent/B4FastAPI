from datetime import UTC, datetime

from sqlalchemy import select

from app.infrastructure.database.interface import CurrentSession
from app.modules.user.common.infrastructure.schema import User

from ..interface import ProfileChanges, ProfileInfo
from ..repository import ProfileRepository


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


class SqlProfileRepository(ProfileRepository):
    def __init__(
        self,
        session: CurrentSession,
    ):
        self._session = session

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
