from dataclasses import dataclass
from typing import Protocol

from app.common.domain.photo import PhotoReference


@dataclass(frozen=True)
class PhotoSnapshot:
    url: str | None
    reference: PhotoReference | None


class PhotoPersistenceError(Exception):
    """Photo reference could not be read or written; commit outcome may be unknown."""


class PhotoRepository(Protocol):
    async def get(self, user_id: int) -> PhotoSnapshot: ...
    async def replace(
        self,
        user_id: int,
        expected_url: str | None,
        url: str | None,
        reference: PhotoReference | None,
    ) -> bool: ...
