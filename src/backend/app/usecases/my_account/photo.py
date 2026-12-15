from collections.abc import AsyncIterable
from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.modules.profile_photo.interface import ProfilePhotoModule

from .profile import GetProfile, GetProfileInput, Output


@dataclass(frozen=True, slots=True)
class UploadPhotoInput(BaseInput):
    user_id: int
    chunks: AsyncIterable[bytes] = field(repr=False)


@dataclass(frozen=True, slots=True)
class DeletePhotoInput(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class ReadPhotoInput(BaseInput):
    user_id: int
    version: str | None


@dataclass(frozen=True, slots=True)
class PhotoData(BaseOutput):
    content: bytes = field(repr=False)


@errors(
    "PROFILE_PHOTO_CONFLICT",
    "PROFILE_UPDATE_FAILED",
    "PROFILE_PHOTO_INVALID",
    "PROFILE_PHOTO_TOO_LARGE",
    "PROFILE_PHOTO_UNAVAILABLE",
)
class UploadPhoto(BaseUseCase[UploadPhotoInput, Output]):
    def __init__(self, photos: ProfilePhotoModule, profile: GetProfile):
        self._photos = photos
        self._profile = profile

    async def execute(self, data: UploadPhotoInput) -> Output:
        await self._photos.upload(data.user_id, data.chunks)
        return await self._profile.execute(GetProfileInput(data.user_id))


@errors("PROFILE_PHOTO_CONFLICT", "PROFILE_UPDATE_FAILED")
class DeletePhoto(BaseUseCase[DeletePhotoInput, Output]):
    def __init__(self, photos: ProfilePhotoModule, profile: GetProfile):
        self._photos = photos
        self._profile = profile

    async def execute(self, data: DeletePhotoInput) -> Output:
        await self._photos.delete(data.user_id)
        return await self._profile.execute(GetProfileInput(data.user_id))


@errors("PROFILE_PHOTO_NOT_FOUND", "PROFILE_PHOTO_UNAVAILABLE")
class ReadPhoto(BaseUseCase[ReadPhotoInput, PhotoData]):
    def __init__(self, photos: ProfilePhotoModule):
        self._photos = photos

    async def execute(self, data: ReadPhotoInput) -> PhotoData:
        return PhotoData(await self._photos.read(data.user_id, data.version))
