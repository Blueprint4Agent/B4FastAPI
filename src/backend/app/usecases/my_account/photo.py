from collections.abc import AsyncIterable

from app.common.usecase import errors
from app.injection import inject
from app.modules.profile_photo.interface import ProfilePhotoModule

from .profile import _profile


@errors(
    "PROFILE_PHOTO_CONFLICT",
    "PROFILE_UPDATE_FAILED",
    "PROFILE_PHOTO_INVALID",
    "PROFILE_PHOTO_TOO_LARGE",
    "PROFILE_PHOTO_UNAVAILABLE",
)
@inject
async def upload_photo(
    user_id: int, chunks: AsyncIterable[bytes], *, photos: ProfilePhotoModule
) -> dict:
    await photos.upload(user_id, chunks)
    return await _profile(user_id)


@errors("PROFILE_PHOTO_CONFLICT", "PROFILE_UPDATE_FAILED")
@inject
async def delete_photo(user_id: int, *, photos: ProfilePhotoModule) -> dict:
    await photos.delete(user_id)
    return await _profile(user_id)


@errors("PROFILE_PHOTO_NOT_FOUND", "PROFILE_PHOTO_UNAVAILABLE")
@inject
async def read_photo(user_id: int, version: str | None, *, photos: ProfilePhotoModule) -> bytes:
    return await photos.read(user_id, version)
