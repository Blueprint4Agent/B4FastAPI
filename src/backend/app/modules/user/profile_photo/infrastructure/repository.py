from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, Text, column, select, table, update
from sqlalchemy.exc import SQLAlchemyError

from app.common.domain.photo import PhotoReference
from app.infrastructure.database.interface import OpenSession

from ..exceptions import PhotoOwnerMissing
from ..repository import PhotoPersistenceError, PhotoRepository, PhotoSnapshot


class SqlPhotoRepository(PhotoRepository):
    """Compare the visible revision before changing the photo columns."""

    def __init__(self, db: OpenSession):
        self._db = db
        self._users = table(
            "users",
            column("id", Integer),
            column("is_active", Boolean),
            column("profile_image_url", Text),
            column("profile_photo", JSON),
            column("updated_at", DateTime(timezone=True)),
        )

    async def get(self, user_id: int) -> PhotoSnapshot:
        try:
            async with self._db() as db:
                row = (
                    await db.execute(
                        select(self._users.c.profile_image_url, self._users.c.profile_photo).where(
                            self._users.c.id == user_id, self._users.c.is_active.is_(True)
                        )
                    )
                ).first()
                if row is None:
                    raise PhotoOwnerMissing()
                return PhotoSnapshot(row.profile_image_url, row.profile_photo)
        except SQLAlchemyError as error:
            raise PhotoPersistenceError("Profile photo persistence failed") from error

    async def replace(
        self,
        user_id: int,
        expected_url: str | None,
        url: str | None,
        reference: PhotoReference | None,
    ) -> bool:
        try:
            async with self._db() as db:
                result = await db.execute(
                    update(self._users)
                    .where(
                        self._users.c.id == user_id,
                        self._users.c.is_active.is_(True),
                        self._users.c.profile_image_url == expected_url,
                    )
                    .values(
                        profile_image_url=url, profile_photo=reference, updated_at=datetime.now(UTC)
                    )
                )
                await db.commit()
                return result.rowcount == 1
        except SQLAlchemyError as error:
            raise PhotoPersistenceError("Profile photo persistence failed") from error
