from collections.abc import AsyncIterable
from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.user.profile_photo.interface import ProfilePhotoModule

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


class UploadPhoto(BaseUseCase[UploadPhotoInput, Output]):
    def __init__(self, photos: ProfilePhotoModule, profile: GetProfile):
        self._photos = photos
        self._profile = profile

    async def execute(self, data: UploadPhotoInput) -> Output:
        await self._photos.upload(data.user_id, data.chunks)
        return await self._profile.execute(GetProfileInput(data.user_id))


class DeletePhoto(BaseUseCase[DeletePhotoInput, Output]):
    def __init__(self, photos: ProfilePhotoModule, profile: GetProfile):
        self._photos = photos
        self._profile = profile

    async def execute(self, data: DeletePhotoInput) -> Output:
        await self._photos.delete(data.user_id)
        return await self._profile.execute(GetProfileInput(data.user_id))


class ReadPhoto(BaseUseCase[ReadPhotoInput, PhotoData]):
    def __init__(self, photos: ProfilePhotoModule):
        self._photos = photos

    async def execute(self, data: ReadPhotoInput) -> PhotoData:
        return PhotoData(await self._photos.read(data.user_id, data.version))
