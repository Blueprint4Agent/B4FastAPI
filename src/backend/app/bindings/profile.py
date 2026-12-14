from app.common.providers.storage import request_storage, storage_identity
from app.modules.profile_photo.infrastructure.storage import StoredProfilePhotos
from app.modules.profile_photo.interface import ProfilePhotoModule


def profile_photos() -> ProfilePhotoModule:
    storage = request_storage.get()
    if storage is None:
        raise RuntimeError("Object storage is unavailable outside the application lifespan")
    return StoredProfilePhotos(storage, storage_identity())
