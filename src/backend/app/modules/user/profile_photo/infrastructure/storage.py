from app.common.domain.photo import PhotoReference
from app.common.logging import get_logger
from app.infrastructure.object_storage.base import ActiveStorage, StorageError, StorageErrorCode

from ..domain.storage import PhotoStorage
from ..exceptions import PhotoNotFound, PhotoUnavailable

logger = get_logger(__name__)


class StoredProfilePhotos(PhotoStorage):
    def __init__(self, storage: ActiveStorage):
        self._storage = storage

    @property
    def identity(self) -> str:
        return self._storage.identity

    async def put(self, key: str, encoded: bytes) -> None:
        try:
            await self._storage.client.put(key, encoded, "image/webp")
        except StorageError:
            raise PhotoUnavailable() from None

    async def read(self, key: str) -> bytes:
        try:
            return (await self._storage.client.get(key)).data
        except StorageError as exc:
            if exc.code == StorageErrorCode.NOT_FOUND:
                raise PhotoNotFound() from None
            raise PhotoUnavailable() from None

    async def cleanup(self, reference: PhotoReference | None) -> None:
        if not reference:
            return
        if reference.get("storage") != self.identity:
            logger.warning(
                "Profile photo cleanup requires original storage (key=%s).", reference.get("key")
            )
            return
        try:
            await self._storage.client.delete(reference["key"])
        except StorageError as exc:
            logger.warning(
                "Profile photo cleanup deferred (key=%s, code=%s).",
                reference["key"],
                exc.code.value,
            )
