import logging
from collections.abc import AsyncIterable
from uuid import uuid4

from app.common.domain.photo import PhotoReference

from .domain.storage import PhotoEncoder, PhotoStorage
from .exceptions import (
    PhotoConflict,
    PhotoNotFound,
    PhotoOwnerMissing,
    PhotoTooLarge,
    PhotoUnavailable,
    PhotoUpdateFailed,
)
from .interface import ProfilePhotoModule
from .repository import PhotoPersistenceError, PhotoRepository

logger = logging.getLogger(__name__)
PHOTO_PATH = "/api/v1/auth/me/photo"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024


class ProfilePhotoModuleImpl(ProfilePhotoModule):
    def __init__(self, repository: PhotoRepository, storage: PhotoStorage, encoder: PhotoEncoder):
        self._repository = repository
        self._storage = storage
        self._encoder = encoder

    async def cleanup(self, reference: PhotoReference | None) -> None:
        if reference:
            await self._storage.cleanup(reference)

    async def _compensate(self, user_id: int, reference: PhotoReference) -> None:
        # Commit errors can be ambiguous: never delete a key without checking DB truth.
        try:
            current = await self._repository.get(user_id)
        except PhotoOwnerMissing:
            pass
        except PhotoPersistenceError:
            logger.warning(
                "Profile photo compensation requires DB review (key=%s).", reference["key"]
            )
            return
        else:
            if current.reference == reference:
                return
        await self.cleanup(reference)

    async def upload(self, user_id: int, chunks: AsyncIterable[bytes]) -> None:
        previous = await self._repository.get(user_id)
        data = bytearray()
        async for chunk in chunks:
            if len(data) + len(chunk) > MAX_UPLOAD_BYTES:
                raise PhotoTooLarge()
            data.extend(chunk)
        encoded = await self._encoder.encode(bytes(data))
        version = uuid4().hex
        reference = {
            "key": f"profile-photos/{user_id}/{version}.webp",
            "storage": self._storage.identity,
        }
        try:
            await self._storage.put(reference["key"], encoded)
        except PhotoUnavailable:
            # A failed remote response may still have written the immutable key.
            await self.cleanup(reference)
            raise
        try:
            changed = await self._repository.replace(
                user_id, previous.url, f"{PHOTO_PATH}?version={version}", reference
            )
        except PhotoPersistenceError:
            await self._compensate(user_id, reference)
            raise PhotoUpdateFailed() from None
        if not changed:
            await self.cleanup(reference)
            raise PhotoConflict()
        await self.cleanup(previous.reference)

    async def delete(self, user_id: int) -> None:
        previous = await self._repository.get(user_id)
        try:
            changed = await self._repository.replace(user_id, previous.url, None, None)
        except PhotoPersistenceError:
            raise PhotoUpdateFailed() from None
        if not changed:
            raise PhotoConflict()
        await self.cleanup(previous.reference)

    async def read(self, user_id: int, version: str | None) -> bytes:
        current = await self._repository.get(user_id)
        if not current.reference or (version and current.url != f"{PHOTO_PATH}?version={version}"):
            raise PhotoNotFound()
        if current.reference.get("storage") != self._storage.identity:
            raise PhotoUnavailable()
        return await self._storage.read(current.reference["key"])
