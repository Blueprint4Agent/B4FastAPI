"""Private profile images; storage failure never replaces the last confirmed photo."""

from collections.abc import AsyncIterable
from uuid import uuid4

from starlette.concurrency import run_in_threadpool

from app.core.error import AuthErrorCode, AuthException
from app.core.observability.logging import get_logger
from app.infrastructure.object_storage.base import ObjectStorage, StorageError, StorageErrorCode
from app.models.profile_photo import PhotoPersistenceError, ProfilePhotos

from .image import normalize_image

logger = get_logger(__name__)
PHOTO_PATH = "/api/v1/auth/me/photo"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024


class StoredProfilePhotos:
    def __init__(self, storage: ObjectStorage, storage_id: str):
        self._storage_id = storage_id
        self.storage = storage

    async def cleanup(self, reference: dict | None) -> None:
        if not reference:
            return
        if reference.get("storage") != self._storage_id:
            logger.warning(
                "Profile photo cleanup requires original storage (key=%s).", reference.get("key")
            )
            return
        try:
            await self.storage.delete(reference["key"])
        except StorageError as exc:
            logger.warning(
                "Profile photo cleanup deferred (key=%s, code=%s).",
                reference["key"],
                exc.code.value,
            )

    async def _compensate(self, user_id: int, reference: dict) -> None:
        # Commit errors can be ambiguous: never delete a key without checking DB truth.
        try:
            current = await ProfilePhotos.get(user_id)
        except AuthException as exc:
            if exc.code != AuthErrorCode.USER_NOT_FOUND.code:
                raise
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
        previous = await ProfilePhotos.get(user_id)
        data = bytearray()
        async for chunk in chunks:
            if len(data) + len(chunk) > MAX_UPLOAD_BYTES:
                raise AuthException(code=AuthErrorCode.PROFILE_PHOTO_TOO_LARGE)
            data.extend(chunk)
        encoded = await run_in_threadpool(normalize_image, bytes(data))
        version = uuid4().hex
        reference = {
            "key": f"profile-photos/{user_id}/{version}.webp",
            "storage": self._storage_id,
        }
        try:
            await self.storage.put(reference["key"], encoded, "image/webp")
        except StorageError:
            # A failed remote response may still have written the immutable key.
            await self.cleanup(reference)
            raise AuthException(code=AuthErrorCode.PROFILE_PHOTO_UNAVAILABLE) from None
        try:
            changed = await ProfilePhotos.replace(
                user_id, previous.url, f"{PHOTO_PATH}?version={version}", reference
            )
        except PhotoPersistenceError:
            await self._compensate(user_id, reference)
            raise AuthException(code=AuthErrorCode.PROFILE_UPDATE_FAILED) from None
        if not changed:
            await self.cleanup(reference)
            raise AuthException(code=AuthErrorCode.PROFILE_PHOTO_CONFLICT)
        await self.cleanup(previous.reference)

    async def delete(self, user_id: int) -> None:
        previous = await ProfilePhotos.get(user_id)
        try:
            changed = await ProfilePhotos.replace(user_id, previous.url, None, None)
        except PhotoPersistenceError:
            raise AuthException(code=AuthErrorCode.PROFILE_UPDATE_FAILED) from None
        if not changed:
            raise AuthException(code=AuthErrorCode.PROFILE_PHOTO_CONFLICT)
        await self.cleanup(previous.reference)

    async def read(self, user_id: int, version: str | None) -> bytes:
        current = await ProfilePhotos.get(user_id)
        if not current.reference or (version and current.url != f"{PHOTO_PATH}?version={version}"):
            raise AuthException(code=AuthErrorCode.PROFILE_PHOTO_NOT_FOUND)
        if current.reference.get("storage") != self._storage_id:
            raise AuthException(code=AuthErrorCode.PROFILE_PHOTO_UNAVAILABLE)
        try:
            return (await self.storage.get(current.reference["key"])).data
        except StorageError as exc:
            code = (
                AuthErrorCode.PROFILE_PHOTO_NOT_FOUND
                if exc.code == StorageErrorCode.NOT_FOUND
                else AuthErrorCode.PROFILE_PHOTO_UNAVAILABLE
            )
            raise AuthException(code=code) from None
